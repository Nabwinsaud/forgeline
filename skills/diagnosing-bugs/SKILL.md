---
name: diagnosing-bugs
description: Diagnose a bug ticket before fixing it - build a red-capable feedback loop, reproduce and minimise, rank falsifiable hypotheses, fix with a regression test at the right seam. Use when the ticket reports something broken, wrong, throwing, flaky or slow.
---

# Diagnosing bugs

Adapted from Matt Pocock's `diagnosing-bugs` skill (MIT, github.com/mattpocock/skills), for factory
agents working unattended in a job worktree.

Redact every secret in anything you show or write to your result: put `<REDACTED>` in its place.

## 1. Build a feedback loop (this is the skill)

With a tight pass/fail signal that goes red on *this* bug, you will find the cause. Without one, no
amount of reading code will. Spend most of your effort here. In order of preference:

1. a failing test at whatever seam reaches the bug (unit, integration, e2e)
2. a curl / HTTP script against the app running locally
3. a CLI call with a fixture input, diffed against known-good output
4. a headless browser script (Playwright) asserting on DOM, console or network
5. a replayed captured payload through the code path in isolation
6. a property / fuzz loop for "sometimes wrong" bugs (1000 random inputs)
7. `git bisect run` with a check script, if it worked at a known commit

Tighten it: faster (narrow scope), sharper (assert the exact symptom, not "didn't crash"), and
deterministic (pin time, seed randomness, isolate files and network).

**Done when** you can name one command you have already run that drives the real bug path,
asserts the ticket's exact symptom, gives the same verdict every run, and takes seconds.

If you truly cannot build one, stop: return `needs_human` with what you tried and what you need
(an environment, a log, a captured request). Do not guess at a fix without a loop.

## 2. Reproduce and minimise

Run the loop and watch it go red with the symptom the ticket describes, not a nearby different
failure. Then cut inputs, steps and config one at a time, re-running after each cut, until every
remaining piece is needed for the failure.

## 3. Hypothesise

Write 3-5 ranked, falsifiable hypotheses before testing any: "if X is the cause, changing Y makes
it disappear". A hypothesis without a prediction is a vibe; drop it. Put the list in your result
summary so reviewers can see the reasoning.

## 4. Instrument

Each probe tests one prediction; change one thing at a time. Prefer a debugger or REPL, then
targeted logs at the boundaries that separate hypotheses. Tag every debug log with a unique prefix
like `[DEBUG-a4f2]` so cleanup is one grep. For slowness, measure a baseline first, then bisect.

## 5. Fix with a regression test

Write the regression test before the fix, at a seam that exercises the real bug pattern. If the
only seam is too shallow to catch it, say so in your result: that is a finding about the design.
Watch it fail, fix the root cause in the shared code (grep every caller), watch it pass, then re-run
the original loop.

## 6. Clean up

- the original loop no longer reproduces the bug
- the regression test passes
- no `[DEBUG-` lines left (grep the prefix), no throwaway scripts committed
- the commit message states the cause that turned out to be true
