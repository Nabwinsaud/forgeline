"""Headless runner: drive the factory without an interactive session.

    forgeline run                    # Claude Code headless (claude -p), default
    forgeline run --runner codex     # Codex CLI (codex exec)

Each agent task becomes one CLI process in the job's worktree. Different jobs run in
parallel (up to `concurrency`); agents inside one stage run in parallel only when the
stage says so. Real token usage and cost are captured from the runner's output.
"""
from __future__ import annotations

import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import compose, config, engine, state, trackers
from .util import PLUGIN_ROOT, FactoryError, load_json, run as sh, write_json


def _frontmatter(path: Path) -> dict:
    text = path.read_text()
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    meta = {}
    for line in text[3:end].splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta


# Stack skills only help when the repo uses that stack; everything else applies to any repo.
STACK_SKILLS = {"go-backend": "go", "python-backend": "python", "react-frontend": "node"}


def skills_text(names: str, cwd: str | Path | None) -> str:
    """The SKILL.md bodies an agent's `skills:` line asks for, for runners that can't load skills.

    Claude Code subagents get their skills preloaded from frontmatter. Headless `claude -p` and
    `codex exec` don't, so without this their agents never saw tdd-workflow, code-review-checklist
    and the rest.
    """
    from . import init
    stacks = set()
    if cwd:
        stacks = {c.get("lang") for c in init.detect(Path(cwd))} if Path(cwd).exists() else set()
    parts = []
    for raw in names.split(","):
        name = raw.strip().split(":")[-1]
        path = PLUGIN_ROOT / "skills" / name / "SKILL.md"
        if not name or not path.exists():
            continue
        if name in STACK_SKILLS and stacks and STACK_SKILLS[name] not in stacks:
            continue
        parts.append(f"### Skill: {name}\n" + compose._strip_frontmatter(path.read_text()).strip())
    return ("## Skills you follow\n\n" + "\n\n".join(parts)) if parts else ""


def _extract_json(text: str) -> dict | None:
    blocks = re.findall(r"```json\s*(\{.*?\})\s*```", text, re.S)
    for raw in reversed(blocks or [text]):
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            continue
    return None


def _claude(task: dict, prompt: str, role: str, tools: str, rcfg: dict) -> tuple[str, dict]:
    cmd = ["claude", "-p", "--model", task["model"], "--output-format", "json",
           "--permission-mode", rcfg.get("claude", {}).get("permission_mode", "acceptEdits"),
           "--add-dir", str(Path(task["result_path"]).parent.parent)]
    if role:
        cmd += ["--append-system-prompt", role]
    if tools:
        cmd += ["--allowedTools", *[t.strip() for t in tools.split(",") if t.strip()]]
    proc = sh(cmd, cwd=task["cwd"], check=False, input=prompt,
              timeout=int(rcfg.get("timeout_minutes", 45)) * 60)
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return proc.stdout + proc.stderr, {}
    usage = out.get("usage") or {}
    return out.get("result", ""), {
        "input_tokens": usage.get("input_tokens", 0) + usage.get("cache_read_input_tokens", 0),
        "output_tokens": usage.get("output_tokens", 0),
        "cost_usd": out.get("total_cost_usd", 0) or 0,
    }


def _codex(task: dict, prompt: str, role: str, tools: str, rcfg: dict) -> tuple[str, dict]:
    last = Path(task["result_path"]).with_suffix(".codex.txt")
    c = rcfg.get("codex", {})
    cmd = ["codex", "exec", "-C", task["cwd"], "-s", c.get("sandbox", "workspace-write"),
           "--skip-git-repo-check", "-o", str(last)]
    if c.get("model"):
        cmd += ["-m", c["model"]]
    cmd.append((role + "\n\n" if role else "") + prompt)
    proc = sh(cmd, check=False, timeout=int(rcfg.get("timeout_minutes", 45)) * 60)
    text = last.read_text() if last.exists() else proc.stdout + proc.stderr
    return text, {}


RUNNERS = {"claude": _claude, "codex": _codex}

# The agent CLI answered with a quota message instead of doing the task. That's not the agent
# failing, so it must not use up an attempt: the factory pauses and the job resumes later.
LIMIT_RE = re.compile(r"(hit your [\w -]{0,20}limit|usage limit (reached|exceeded)|rate limit reached|"
                      r"out of (credits|quota)|quota exceeded)", re.I)


class UsageLimit(FactoryError):
    pass


# Errors from the model API or the network, not from the agent's work. Retried on the same attempt.
TRANSIENT_RE = re.compile(r"(overloaded|internal server error|bad gateway|service unavailable|gateway timeout|"
                          r"api error: 5\d\d|\b529\b|econnreset|etimedout|socket hang up|network error|"
                          r"connection (reset|refused|error|closed))", re.I)
BACKOFF_SECONDS = (30, 120, 300)


def run_task(task: dict, runner: str) -> None:
    rcfg = config.factory_config().get("runner", {})
    role_text, tools = "", ""
    if task.get("role_path"):
        rp = Path(task["role_path"])
        role_text = compose._strip_frontmatter(rp.read_text())
        meta = _frontmatter(rp)
        tools = meta.get("tools", "")
        skills = skills_text(meta.get("skills", ""), task.get("cwd"))
        if skills:
            role_text = role_text.rstrip() + "\n\n" + skills
    prompt = Path(task["brief_path"]).read_text()
    result_path = Path(task["result_path"])
    for wait in (*BACKOFF_SECONDS, None):
        final, usage = RUNNERS[runner](task, prompt, role_text, tools, rcfg)
        if result_path.exists() or _extract_json(final) or LIMIT_RE.search(final or ""):
            break
        if wait is None or not TRANSIENT_RE.search(final or ""):
            break
        time.sleep(wait)  # an API or network hiccup is not a failed attempt
    if result_path.exists():
        data = load_json(result_path)
    elif not _extract_json(final) and LIMIT_RE.search(final or ""):
        raise UsageLimit((final or "").strip()[:200])
    else:
        data = _extract_json(final) or {"status": "fail", "summary": "agent returned no result JSON",
                                         "raw": (final or "")[-4000:]}
    if usage and not (data.get("usage") or {}).get("cost_usd"):
        data["usage"] = usage
    write_json(result_path, data)


def _run_group(tasks: list[dict], runner: str, log) -> None:
    parallel = tasks[0].get("parallel") and len(tasks) > 1
    try:
        if parallel:
            with ThreadPoolExecutor(max_workers=len(tasks)) as ex:
                list(ex.map(lambda t: _safe(t, runner, log), tasks))
        else:
            for t in tasks:
                _safe(t, runner, log)
    except UsageLimit:
        engine.release(tasks[0]["job"])  # hand the attempt back; nothing was really tried
        raise
    try:
        job = engine.complete(tasks[0]["job"])
        log(f"{job['id']}: {tasks[0]['stage']} -> {job['stage']} ({job['status']})")
    except FactoryError as e:
        log(f"{tasks[0]['job']}: {e}")


def _safe(task, runner, log):
    log(f"{task['job']}: {task['stage']}#{task['attempt']} {task['agent']} ({task['model']}) ...")
    try:
        run_task(task, runner)
    except UsageLimit:
        raise
    except Exception as e:  # a crashed agent is a failed result, never a crashed factory
        write_json(Path(task["result_path"]), {"status": "fail", "summary": f"runner error: {e}"})


def _repo_lock():
    """One `forgeline run` per repo. The OS drops the lock if the process dies, so a crash never
    leaves the repo locked."""
    try:
        import fcntl
    except ImportError:  # shortcut: no lock on Windows, upgrade with msvcrt.locking if users need it
        return None
    path = config.state_dir() / "runner.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    f = path.open("a+")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        f.seek(0)
        pid = f.read().strip() or "?"
        f.close()
        raise FactoryError(f"another `forgeline run` is already working on this repo (pid {pid}). "
                           "Watch it with `forgeline watch`.")
    f.seek(0)
    f.truncate()
    f.write(str(os.getpid()))
    f.flush()
    return f


def loop(runner: str | None = None, once: bool = False, max_ticks: int = 500, poll_seconds: int = 60,
         pull: bool = True, log=None) -> None:
    log = log or (lambda m: print(m, flush=True))
    runner = runner or config.factory_config().get("runner", {}).get("default", "claude")
    if runner not in RUNNERS:
        raise FactoryError(f"unknown runner {runner}; choose {sorted(RUNNERS)}")
    lock = _repo_lock()  # noqa: F841  held until this process exits
    owner = f"runner:{os.getpid()}"
    engine.reclaim_orphans(owner)
    if pull:
        for j in trackers.pull():
            log(f"enqueued {j['id']}: {j['ticket']['title']}")
    workers = config.factory_config().get("concurrency", 3)
    for _ in range(max_ticks):
        tasks = engine.dispatch(owner=owner)
        if not tasks:
            waiting = [j for j in state.all_jobs() if j["status"] == "active" and not j.get("lock")]
            if waiting and not once:
                log(f"waiting on {[j['id'] + '@' + j['stage'] for j in waiting]}; next check in {poll_seconds}s")
                time.sleep(poll_seconds)
                continue
            log("nothing left to do")
            return
        groups: dict[tuple, list] = {}
        for t in tasks:
            groups.setdefault((t["job"], t["stage"]), []).append(t)
        try:
            with ThreadPoolExecutor(max_workers=workers) as ex:
                list(ex.map(lambda g: _run_group(g, runner, log), groups.values()))
        except UsageLimit as e:
            log(f"paused: the agent CLI hit a usage limit ({e}). No attempts were used. "
                "Run `forgeline run` again after it resets.")
            return
        if once:
            return
