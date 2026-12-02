# Getting started

This walks one real repo from zero to its first shipped ticket.

## 1. Install the plugin (once per machine)

```text
/plugin marketplace add Nabwinsaud/forgeline
/plugin install forgeline@forgeline
```

Check: `/plugin` lists `forgeline`, and in a shell inside Claude Code `forgeline version` works.

## 2. Initialise your app repo

Open Claude Code in your app repo and run `/forgeline:init`. It:

1. Detects your stack: Go, Node/TypeScript (React, Vue, Svelte, Next...), Python, Rust, Java/Kotlin
   (Maven, Gradle), Ruby. At the root, in `backend/` + `frontend/` style folders, or in monorepo
   `apps/*`, `packages/*`, `services/*`. No language marker? It uses your Makefile's `check`, `lint`
   and `test` targets.
2. Writes `.factory/`: `config.json` (areas and the commands your repo already has, using your
   package manager), a stack-specific `checks.sh` gate (with your CI's check commands listed as
   comments to pick from), `domain.md`, `reviewers/`, `agents/`.
3. Installs rule packs into `.claude/rules/forgeline/` (common plus your languages).
4. Interviews you to fill `domain.md` with your real business rules.
5. Runs your gate once and fixes the *script* until it matches how your repo is really verified.

CLI equivalent: `forgeline init [--tracker github] [--rules go,typescript]`.

**Starting from an empty repo?** That's fine. With no code yet, the gate passes so the first ticket
can create the skeleton. Then run `forgeline init --checks-only` to re-detect the stack and rewrite
`checks.sh`, areas and commands without touching anything else. `forgeline doctor` reminds you.

Commit `.factory/` and `.claude/rules/forgeline/` so your team shares the same factory.

## 3. Describe your business

`.factory/domain.md` is what every agent reads before doing anything. Good content:

```markdown
## Invariants (never break)
- A booking slot can never be double-booked.
- Every query on tenant data filters by tenant_id.

## High-risk areas (always need a human)
- backend/internal/billing/, backend/internal/auth/
```

Add domain experts as reviewers in `.factory/reviewers/` and list them in `config.json → domain_reviewers`.

### Start from a domain pack

Packs are ready-made rules for common kinds of product. Each adds rules to `domain.md`, a reviewer
that only checks those rules, and (for most) a gate check that judges only the lines a branch adds.

```sh
forgeline pack list
forgeline pack add money       # exact amounts, no floats, idempotent charges, append-only ledger
forgeline pack add auth        # authz on every record, tenant filters, no disabled TLS or hardcoded secrets
forgeline pack add api         # don't break clients, validate input, one error shape, pagination
forgeline pack add web-app     # loading/empty/error states, accessibility, no raw HTML
```

Or `forgeline init --packs money,auth`. Re-adding updates a pack in place; `forgeline pack remove`
takes it out. A pack is just a folder (`pack.json`, `domain.md`, `reviewer.md`, `checks.sh`), so you
can write your own and share it: `forgeline pack add ./packs/clinic` or
`forgeline pack add https://github.com/you/forgeline-pack-clinic`. A pack adds shell commands to your
gate, so read what it adds before you commit.

## 4. Connect your tools (optional; local works out of the box)

| Tracker | config.json | Credentials |
|---|---|---|
| local | `"type": "local"` | none: `forgeline ticket add` |
| GitHub Issues | `"type": "github", "repo": "owner/app"` | `gh auth login` |
| Jira | `"type": "jira", "base_url", "jql", "status_map"` | `JIRA_EMAIL`, `JIRA_API_TOKEN` |
| Linear | `"type": "linear", "team_key", "ready_state"` | `LINEAR_API_KEY` |

Git host: `vcs.type = "github"` opens real PRs; `local` merges into your local base branch.
Environments: `envs.dev` / `envs.stg` as `url_poll` (waits until `/version` shows the merged commit) or
`command` (any script; exit 0 = deployed, 75 = not yet).

Run `forgeline doctor` after every change.

## 5. First ticket

```text
/forgeline:do add GET /healthz returning {"status":"ok"}
```

Or from a terminal: `forgeline do "add GET /healthz returning {\"status\":\"ok\"}"` (add `--queue` to
only enqueue). To batch work instead, `/forgeline:ticket add ...` a few tickets, then `/forgeline:run`.

Keep `forgeline watch` open in a second pane: a live view of every job, its place in the
pipeline, time, cost, the latest verdicts and any questions. Afterwards, `forgeline replay <job>`
tells the whole story: every stage, every agent's verdict and findings, rebases, and the merge. The job runs intake → spec → build → test → security → gate → PR → review →
approve, then stops at `awaiting_human`, because new repos start with auto-merge off. Review the PR and run
`/forgeline:approve <job>`.

You don't need a terminal to approve: approving the PR on GitHub, or commenting `/approve` on the PR or
the ticket, works too. The next `forgeline run` sees it and merges.

### When things go wrong

- **Usage limit or API errors.** A usage-limit reply pauses the run without using an attempt; run again
  after it resets. Overloaded or network errors are retried on the same attempt (after 30s, 2m, 5m).
- **Two runners.** Only one `forgeline run` works on a repo at a time; a second one exits and tells you.
  If a runner crashes, the next one takes over its jobs right away.
- **Cost.** Each job pauses at `policy.max_cost_usd` (default $10) and asks before spending more.

### When the factory has questions

If a ticket leaves open something that changes what gets built, intake (or the spec writer) asks
1 to 3 short questions instead of guessing, each with the default it would pick. They're posted on
the ticket, and `forgeline status` shows them. Reply on the ticket (GitHub, Jira, or the local
ticket) or run `forgeline answer <job> "..."`. The job picks up again with your answers in every
agent's brief.

### Let it learn

After a handful of jobs, run `forgeline learn`. It finds problems reviewers keep flagging across
jobs (those belong in `domain.md` or `checks.sh`, so builders get them right first time), gate
checks that fail and then pass on the same commit (flaky), and what tickets of each size really
cost. `forgeline learn --apply` appends the recurring ones to `domain.md` for you to review, and
`/forgeline:learn` has an agent decide which should be a rule and which a check.

## 6. Turn it up

After a few good tickets:

- `policy.auto_merge_max_risk: "low"`: low-risk tickets merge themselves.
- `forgeline run` headless from cron or CI for unattended runs.
- `/forgeline:report`: shows where the factory spends time and money, and what to tune.
