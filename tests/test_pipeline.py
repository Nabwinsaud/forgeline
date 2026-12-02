"""End-to-end pipeline tests with a simulated agent crew.  python3 -m unittest discover tests"""
import unittest
from pathlib import Path

from helpers import Crew, git, make_repo, use_repo

from forgeline import config, engine, learn, scripts, state, trackers, watch
from forgeline.adapters.tracker_local import LocalTracker
from forgeline.util import load_json


def add_ticket(title, body=""):
    return LocalTracker({}, config.project()["name"]).add(title, body)


class PipelineTest(unittest.TestCase):
    def test_low_risk_ships_end_to_end_with_review_loop(self):
        repo = make_repo("ship")
        t = add_ticket("Say hello", "Add backend/hello.txt")
        job_id = trackers.pull()[0]["id"]

        crew = Crew(script={("review", 1, "code-reviewer"): ("changes_requested",
                                                            {"findings": [{"issue": "rename var"}]})})
        crew.run_until_idle()
        job = state.load(job_id)

        self.assertEqual(job["status"], "complete", job.get("status_reason"))
        self.assertEqual(job["attempts"]["build"], 2)
        brief2 = (state.briefs_dir(job_id) / "build.2.backend-builder.md").read_text()
        self.assertIn("rename var", brief2)                       # reviewer feedback reached the builder
        self.assertIn("AC1: hello exists", brief2)                # spec from spec-writer result is shared
        self.assertNotIn(("build", 1, "frontend-builder"), crew.seen)  # area filter
        self.assertIn(("review", 1, "domain-business-rules"), crew.seen)  # domain reviewer joined
        self.assertEqual(git(repo, "show", "main:backend/hello.txt"), "attempt 2")
        ticket = load_json(repo / ".factory" / "tickets" / f"{t['key']}.json")
        self.assertEqual(ticket["status"], "done")
        self.assertFalse(Path(job["worktree"]).exists())          # worktree cleaned up

    def test_medium_risk_waits_for_human_then_merges(self):
        repo = make_repo("medium")
        add_ticket("Medium change")
        job_id = trackers.pull()[0]["id"]
        crew = Crew(risk="medium")
        crew.run_until_idle()
        job = state.load(job_id)
        self.assertEqual((job["status"], job["paused_stage"]), ("awaiting_human", "merge"))
        self.assertNotIn("backend/hello.txt", git(repo, "ls-tree", "-r", "main", "--name-only"))

        engine.human(job_id, "approve", note="reviewed the PR")
        crew.run_until_idle()
        self.assertEqual(state.load(job_id)["status"], "complete")

    def test_new_repo_default_policy_never_auto_merges(self):
        make_repo("safe", policy={"auto_merge_max_risk": "none"})
        add_ticket("Tiny change")
        job_id = trackers.pull()[0]["id"]
        Crew(risk="low").run_until_idle()
        self.assertEqual(state.load(job_id)["status"], "awaiting_human")

    def test_gate_failure_loops_then_blocks(self):
        make_repo("gatefail", gate="echo nope; exit 1")
        add_ticket("Never passes")
        job_id = trackers.pull()[0]["id"]
        Crew().run_until_idle()
        job = state.load(job_id)
        self.assertEqual(job["status"], "blocked")
        self.assertIn("max attempts", job["status_reason"])

    def test_intake_reject(self):
        make_repo("reject")
        add_ticket("Nonsense")
        job_id = trackers.pull()[0]["id"]
        Crew(script={("intake", 1, "intake"): ("reject", {})}).run_until_idle()
        self.assertEqual(state.load(job_id)["status"], "rejected")

    def test_resume_completes_results_left_by_a_dead_session(self):
        make_repo("resume")
        add_ticket("Resume me")
        job_id = trackers.pull()[0]["id"]
        tasks = engine.dispatch()
        from forgeline.util import write_json
        write_json(Path(tasks[0]["result_path"]), {"status": "pass", "summary": "ok",
                                                   "data": {"risk": "low", "areas": ["backend"]}})
        # session "dies" here without calling complete(); the next dispatch picks it up
        engine.dispatch()
        job = state.load(job_id)
        self.assertNotEqual(job["stage"], "intake")

    def test_tasks_carry_plugin_subagent_types(self):
        make_repo("types")
        add_ticket("Types")
        trackers.pull()
        task = engine.dispatch()[0]
        self.assertEqual(task["subagent_type"], "forgeline:intake")
        self.assertTrue(task["role_path"].endswith("agents/intake.md"))


def commit_on_main(repo, path, text, msg):
    """Someone else merges to main while the job is in flight."""
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text(text)
    git(repo, "add", path)
    git(repo, "commit", "-qm", msg)


class DoTest(unittest.TestCase):
    def test_do_ships_from_one_sentence(self):
        repo = make_repo("do")
        job = trackers.do("Say hello", "Add backend/hello.txt")
        self.assertEqual(trackers.pull(), [])                     # not enqueued twice
        Crew().run_until_idle()
        job = state.load(job["id"])
        self.assertEqual(job["status"], "complete", job.get("status_reason"))
        ticket = load_json(repo / ".factory" / "tickets" / f"{job['ticket']['key']}.json")
        self.assertEqual(ticket["status"], "done")

    def test_do_uses_local_tickets_even_when_repo_uses_jira(self):
        repo = make_repo("do-jira")
        cfg = load_json(repo / ".factory" / "config.json")
        cfg["tracker"] = {"type": "jira", "site": "https://x.atlassian.net", "jql": "x"}
        from forgeline.util import write_json
        write_json(repo / ".factory" / "config.json", cfg)
        config.reload()
        job = trackers.do("Say hello")
        self.assertIsInstance(trackers.get_for(job), LocalTracker)


class QuestionsTest(unittest.TestCase):
    QS = {"questions": ["Should archived groups show? (default: no)", "Who can export? (default: admins)"]}

    def test_intake_asks_then_resumes_with_answers_in_every_brief(self):
        repo = make_repo("ask")
        t = add_ticket("Export groups")
        job_id = trackers.pull()[0]["id"]
        crew = Crew(script={("intake", 1, "intake"): ("needs_human", self.QS)})
        crew.run_until_idle()
        job = state.load(job_id)
        self.assertEqual(job["status"], "awaiting_human")
        self.assertTrue(job["questions"]["open"])
        ticket = load_json(repo / ".factory" / "tickets" / f"{t['key']}.json")
        posted = ticket["comments"][-1]["text"]
        self.assertTrue(posted.startswith("Forgeline has a few questions"))
        self.assertIn("2. Who can export? (default: admins)", posted)

        engine.answer(job_id, "No archived groups. Only admins.")
        crew.run_until_idle()
        job = state.load(job_id)
        self.assertEqual(job["status"], "complete", job.get("status_reason"))
        brief = (state.briefs_dir(job_id) / "build.1.backend-builder.md").read_text()
        self.assertIn("Answers from the ticket author", brief)
        self.assertIn("Only admins.", brief)
        self.assertIn("Q: Who can export?", brief)

    def test_reply_on_the_ticket_resumes_the_job(self):
        repo = make_repo("ask-reply")
        t = add_ticket("Export groups")
        job_id = trackers.pull()[0]["id"]
        Crew(script={("intake", 1, "intake"): ("needs_human", self.QS)}).run_until_idle()
        self.assertEqual(trackers.check_answers(), [])          # our own question comment isn't an answer
        import time
        time.sleep(1.1)                                           # replies are compared by timestamp (seconds)
        LocalTracker({}, config.project()["name"]).comment(t["key"], "no, and admins only")
        trackers.pull()                                           # pull also checks for answers
        job = state.load(job_id)
        self.assertEqual((job["status"], job["stage"]), ("active", "intake"))
        self.assertEqual(job["answers"][0]["answer"], "no, and admins only")

    def test_needs_human_without_questions_is_a_plain_pause(self):
        make_repo("ask-none")
        add_ticket("Legal stuff")
        job_id = trackers.pull()[0]["id"]
        Crew(script={("intake", 1, "intake"): ("needs_human", {})}).run_until_idle()
        job = state.load(job_id)
        self.assertEqual(job["status"], "awaiting_human")
        self.assertNotIn("questions", job)
        with self.assertRaises(Exception):
            engine.answer(job_id, "whatever")


class WatchTest(unittest.TestCase):
    def test_watch_frame_and_replay_tell_the_story(self):
        make_repo("watch")
        add_ticket("Say hello")
        add_ticket("Export groups")
        a, b = (j["id"] for j in trackers.pull())
        Crew(script={("review", 1, "code-reviewer"): ("changes_requested", {"findings": [{"issue": "rename var"}]}),
                     ("intake", 1, "intake"): ("pass", {})}).run_until_idle()
        # second ticket: ask a question so it waits
        job_b = state.load(b)
        self.assertEqual(state.load(a)["status"], "complete")

        out = watch.frame(color=False)
        self.assertIn("forgeline watch", out)
        self.assertIn("Say hello", out)
        self.assertIn("shipped", out)

        story = watch.replay(a)
        self.assertIn("review#1", story)
        self.assertIn("code-reviewer: ↺", story)
        self.assertIn("- rename var", story)
        self.assertIn("merge#1", story)
        self.assertIn("total", story)
        self.assertTrue(job_b)

    def test_watch_shows_open_questions_and_rail(self):
        make_repo("watch-q")
        add_ticket("Vague")
        job_id = trackers.pull()[0]["id"]
        Crew(script={("intake", 1, "intake"): ("needs_human", {"questions": ["Which screen? (default: home)"]})}
             ).run_until_idle()
        out = watch.frame(color=False)
        self.assertIn("? 1. Which screen? (default: home)", out)
        self.assertIn(f"forgeline answer {job_id}", out)
        self.assertIn("intake ‖", out)
        self.assertIn("spec ·", out)


class LearnTest(unittest.TestCase):
    def test_recurring_findings_become_domain_rules(self):
        repo = make_repo("learn")
        for title in ("One", "Two", "Three"):
            add_ticket(title)
        ids = [j["id"] for j in trackers.pull()]
        money = {"findings": [{"severity": "blocking", "issue": "Amounts are stored as float64 instead of paisa",
                               "fix": "use ledger.Paisa"}]}
        money2 = {"findings": [{"severity": "major", "issue": "float64 used for amounts; must be paisa int64"}]}
        nit = {"findings": [{"severity": "nit", "issue": "rename variable x"}]}
        Crew().run_until_idle()
        # three shipped jobs; reviewers flagged the same problem (worded differently) in two of them
        for jid, f in zip(ids, (money, money2, nit)):
            p = state.results_dir(jid) / "review.1.code-reviewer.json"
            from forgeline.util import write_json
            write_json(p, {"status": "changes_requested", "summary": "x", "data": f})
        res = learn.analyse()
        rec = res["recurring_findings"]
        self.assertEqual(len(rec), 1, rec)
        self.assertEqual(len(rec[0]["jobs"]), 2)
        self.assertEqual(rec[0]["fix"], "use ledger.Paisa")
        self.assertIn("small", res["cost_by_size"])

        self.assertEqual(learn.apply(res), 1)
        domain = (repo / ".factory" / "domain.md").read_text()
        self.assertIn("## Lessons from past reviews", domain)
        self.assertIn("paisa", domain.lower())
        self.assertEqual(learn.apply(res), 0)  # idempotent

    def test_flaky_gate_is_detected(self):
        make_repo("flaky")
        add_ticket("Flaky")
        job_id = trackers.pull()[0]["id"]
        Crew().run_until_idle()
        job = state.load(job_id)
        gate = next(h for h in job["history"] if h["stage"] == "gate")
        job["history"].insert(job["history"].index(gate), {**gate, "status": "fail", "summary": "timeout in e2e"})
        state.save(job)
        flaky = learn.flaky_gate()
        self.assertTrue(any(f["job"] == job_id for f in flaky))


class SafeMergeTest(unittest.TestCase):
    def test_rebases_on_moved_main_and_regates_before_merging(self):
        repo = make_repo("moved", gate="test -f backend/hello.txt && test -f backend/other.txt")
        commit_on_main(repo, "backend/other.txt", "x\n", "seed other")
        add_ticket("Say hello")
        job_id = trackers.pull()[0]["id"]

        def land_other_work(t):
            if (t["stage"], t["attempt"]) == ("approve", 1):
                commit_on_main(repo, "backend/notes.txt", "merged meanwhile\n", "other ticket merged")

        Crew(on_task=land_other_work).run_until_idle()
        job = state.load(job_id)
        self.assertEqual(job["status"], "complete", job.get("status_reason"))
        self.assertEqual(len(job["rebases"]), 1)
        # the merged branch contains the work that landed while it was in review
        self.assertEqual(git(repo, "show", "main:backend/notes.txt"), "merged meanwhile")
        self.assertEqual(git(repo, "show", "main:backend/hello.txt"), "attempt 1")
        merge_run = [h for h in job["history"] if h["stage"] == "merge"]
        self.assertEqual([h["status"] for h in merge_run], ["pass"])

    def test_conflict_with_moved_main_goes_back_to_builder(self):
        repo = make_repo("conflict")
        add_ticket("Say hello")
        job_id = trackers.pull()[0]["id"]

        def world(t):
            if (t["stage"], t["attempt"]) == ("approve", 1):
                commit_on_main(repo, "backend/hello.txt", "someone else's hello\n", "conflicting change")
            if (t["stage"], t["attempt"], t["agent"]) == ("build", 2, "backend-builder"):
                git(t["cwd"], "rebase", "-X", "theirs", "main")  # the builder resolves the conflict

        crew = Crew(on_task=world)
        crew.run_until_idle()
        job = state.load(job_id)
        self.assertEqual(job["status"], "complete", job.get("status_reason"))
        merges = [h["status"] for h in job["history"] if h["stage"] == "merge"]
        self.assertEqual(merges, ["changes_requested", "pass"])
        brief2 = (state.briefs_dir(job_id) / "build.2.backend-builder.md").read_text()
        self.assertIn("merge conflict", brief2)
        self.assertIn("backend/hello.txt", brief2)
        self.assertEqual(git(repo, "show", "main:backend/hello.txt"), "attempt 2")

    def test_rebase_can_be_turned_off(self):
        repo = make_repo("norebase", policy={"auto_merge_max_risk": "low", "protected_paths": [],
                                              "rebase_before_merge": False})
        add_ticket("Say hello")
        job_id = trackers.pull()[0]["id"]

        def land(t):
            if (t["stage"], t["attempt"]) == ("approve", 1):
                commit_on_main(repo, "backend/notes.txt", "meanwhile\n", "other")

        Crew(on_task=land).run_until_idle()
        job = state.load(job_id)
        self.assertEqual(job["status"], "complete", job.get("status_reason"))
        self.assertNotIn("rebases", job)

    def test_github_workspace_branches_from_fresh_remote_not_stale_local_main(self):
        repo = make_repo("stale")
        origin = repo.parent / "stale-origin.git"
        git(repo.parent, "clone", "-q", "--bare", str(repo), str(origin))
        git(repo, "remote", "add", "origin", str(origin))
        git(repo, "fetch", "-q", "origin")
        # another machine merges to origin/main; the local main checkout never pulls
        other = repo.parent / "stale-other"
        git(repo.parent, "clone", "-q", str(origin), str(other))
        git(other, "config", "user.email", "o@test")
        git(other, "config", "user.name", "o")
        commit_on_main(other, "backend/merged.txt", "from PR #1\n", "PR #1")
        git(other, "push", "-q", "origin", "main")

        cfg_path = repo / ".factory" / "config.json"
        cfg = load_json(cfg_path)
        cfg["vcs"] = {**cfg.get("vcs", {}), "type": "github", "repo": "me/stale", "base_branch": "main"}
        from forgeline.util import write_json
        write_json(cfg_path, cfg)
        config.reload()

        job = {"id": "job-stale", "project": config.project()["name"]}
        status, summary, _ = scripts.workspace(job, {})
        self.assertEqual(status, "pass", summary)
        self.assertEqual(job["base_ref"], "origin/main")
        self.assertTrue((Path(job["worktree"]) / "backend" / "merged.txt").exists())
        self.assertFalse((repo / "backend" / "merged.txt").exists())  # local main still stale


if __name__ == "__main__":
    unittest.main()


class UsageLimitTest(unittest.TestCase):
    def test_quota_message_pauses_the_factory_without_using_an_attempt(self):
        from forgeline import runner
        make_repo("quota")
        add_ticket("Add hello")
        trackers.pull()
        calls = []

        def out_of_quota(task, prompt, role, tools, rcfg):
            calls.append(task["agent"])
            return "You've hit your 5-hour limit · resets 9:45pm", {}

        old = runner.RUNNERS["claude"]
        runner.RUNNERS["claude"] = out_of_quota
        logs = []
        try:
            runner.loop("claude", pull=False, max_ticks=5, log=logs.append)
        finally:
            runner.RUNNERS["claude"] = old
        job = state.all_jobs()[0]
        self.assertEqual(calls, ["intake"])          # stopped after the first quota reply
        self.assertEqual(job["status"], "active")    # not blocked
        self.assertIsNone(job.get("lock"))
        self.assertEqual(job["attempts"].get("intake", 0), 0)
        self.assertEqual(job["history"], [])
        self.assertTrue(any("usage limit" in m for m in logs), logs)


class HeadlessSkillsTest(unittest.TestCase):
    def test_headless_agents_get_their_skills_filtered_by_stack(self):
        from forgeline import runner
        from forgeline.util import AGENTS_DIR
        repo = make_repo("skills")  # a Go backend
        names = runner._frontmatter(AGENTS_DIR / "backend-builder.md")["skills"]
        text = runner.skills_text(names, repo)
        for want in ("tdd-workflow", "lean-change", "diagnosing-bugs", "go-backend", "verification-loop"):
            self.assertIn(f"### Skill: {want}", text)
        self.assertNotIn("### Skill: python-backend", text)  # not a Python repo
        self.assertNotIn("name: tdd-workflow", text)       # frontmatter stripped

        seen = {}

        def fake(task, prompt, role, tools, rcfg):
            seen["role"] = role
            return '{"status": "pass", "summary": "ok"}', {}

        (repo / "go.brief").write_text("brief")
        task = {"role_path": str(AGENTS_DIR / "code-reviewer.md"), "brief_path": str(repo / "go.brief"),
                "result_path": str(repo / "r.json"), "cwd": str(repo)}
        old = runner.RUNNERS["claude"]
        runner.RUNNERS["claude"] = fake
        try:
            runner.run_task(task, "claude")
        finally:
            runner.RUNNERS["claude"] = old
        self.assertIn("### Skill: code-review-checklist", seen["role"])
        self.assertIn("### Skill: lean-change", seen["role"])


class RobustRunnerTest(unittest.TestCase):
    def test_review_rerun_only_asks_the_reviewer_who_objected(self):
        make_repo("rerun")
        add_ticket("Say hello")
        trackers.pull()
        crew = Crew(script={("review", 1, "code-reviewer"): ("changes_requested", {"findings": [{"issue": "x"}]})})
        crew.run_until_idle()
        self.assertIn(("review", 2, "code-reviewer"), crew.seen)
        self.assertNotIn(("review", 2, "security-reviewer"), crew.seen)
        self.assertNotIn(("review", 2, "domain-business-rules"), crew.seen)
        self.assertEqual(state.all_jobs()[0]["status"], "complete")

    def test_everyone_reviews_again_when_the_approver_sent_it_back(self):
        make_repo("rerun-all")
        add_ticket("Say hello")
        trackers.pull()
        crew = Crew(script={("approve", 1, "approver"): ("changes_requested", {"findings": [{"issue": "y"}]})})
        crew.run_until_idle()
        self.assertIn(("review", 2, "security-reviewer"), crew.seen)

    def test_budget_cap_pauses_and_approve_adds_more(self):
        make_repo("budget", policy={"max_cost_usd": 0.05})
        add_ticket("Say hello")
        job_id = trackers.pull()[0]["id"]
        Crew().run_until_idle()
        job = state.load(job_id)
        self.assertEqual((job["status"], job.get("paused_for")), ("awaiting_human", "budget"))
        self.assertIn("budget: spent", job["status_reason"])
        stage = job["paused_stage"]
        job = engine.human(job_id, "approve")
        self.assertEqual((job["status"], job["stage"]), ("active", stage))
        self.assertGreater(job["budget_usd"], 0.05)

    def test_transient_api_error_retries_the_same_attempt(self):
        from forgeline import runner
        repo = make_repo("transient")
        (repo / "b.md").write_text("brief")
        replies = iter(["API Error: 529 Overloaded", '{"status": "pass", "summary": "done"}'])
        calls = []

        def flaky(task, prompt, role, tools, rcfg):
            calls.append(1)
            return next(replies), {}

        old, old_backoff = runner.RUNNERS["claude"], runner.BACKOFF_SECONDS
        runner.RUNNERS["claude"], runner.BACKOFF_SECONDS = flaky, (0, 0, 0)
        try:
            runner.run_task({"brief_path": str(repo / "b.md"), "result_path": str(repo / "r.json"),
                             "cwd": str(repo)}, "claude")
        finally:
            runner.RUNNERS["claude"], runner.BACKOFF_SECONDS = old, old_backoff
        self.assertEqual(len(calls), 2)
        self.assertEqual(load_json(repo / "r.json")["status"], "pass")

    def test_only_one_runner_per_repo(self):
        from forgeline import runner
        from forgeline.util import FactoryError
        make_repo("lock")
        first = runner._repo_lock()
        try:
            with self.assertRaises(FactoryError) as ctx:
                runner._repo_lock()
            self.assertIn("already working on this repo", str(ctx.exception))
        finally:
            first.close()
        runner._repo_lock().close()  # free again once the first runner is gone

    def test_crashed_runner_lock_is_reclaimed_right_away(self):
        make_repo("orphan")
        add_ticket("Say hello")
        job_id = trackers.pull()[0]["id"]
        tasks = engine.dispatch(owner="runner:99999")
        self.assertTrue(tasks)
        engine.reclaim_orphans("runner:1")
        again = engine.dispatch(owner="runner:1")
        self.assertEqual([t["agent"] for t in again], [t["agent"] for t in tasks])
        self.assertEqual(state.load(job_id)["lock"]["owner"], "runner:1")

    def test_approve_comment_on_the_ticket_merges_without_a_terminal(self):
        repo = make_repo("approve-comment")
        t = add_ticket("Medium change")
        job_id = trackers.pull()[0]["id"]
        crew = Crew(risk="medium")
        crew.run_until_idle()
        job = state.load(job_id)
        self.assertEqual((job["status"], job["paused_stage"]), ("awaiting_human", "merge"))
        job["paused_at"] = "2000-01-01T00:00:00+00:00"
        state.save(job)
        ticket = load_json(repo / ".factory" / "tickets" / f"{t['key']}.json")
        self.assertIn("/approve", ticket["comments"][-1]["text"])   # the pause comment says how
        LocalTracker({}, config.project()["name"]).comment(t["key"], "LGTM")       # not an approval
        self.assertEqual(trackers.check_approvals(), [])
        LocalTracker({}, config.project()["name"]).comment(t["key"], "/approve looks good")
        self.assertEqual(len(trackers.check_approvals()), 1)
        crew.run_until_idle()
        self.assertEqual(state.load(job_id)["status"], "complete")
