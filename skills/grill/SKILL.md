---
name: grill
description: Grill the user about a feature or bug until it is clear enough for the factory, then file it as a ticket. Use when the user says /forgeline:grill, "grill me", or has a vague idea they want built. Vague tickets are the main reason factory runs waste money.
---

# Grill a ticket before the factory builds it

Adapted from Matt Pocock's `grilling` skill (MIT, github.com/mattpocock/skills).

A vague ticket costs a full factory run to find out it was vague. A few minutes of questions up
front is the cheapest fix there is. Interview the user until you both agree on what "done" means,
then write the ticket.

## How to grill

Map the request as a **decision tree**: every decision branches into the decisions that hang off it.

Work in **rounds**. The **frontier** is every decision whose prerequisites are already settled: the
questions you can ask now without guessing at answers you haven't heard yet. Ask the whole frontier
in one round, number each question and give your recommended answer. Then wait.

```
❓ **Q1** - **<title>**: <question, with choices when there are some>

➡️ <your recommended answer>

---

❓ **Q2** - **<title>**: <question>

➡️ <your recommended answer>
```

Word each question so "yes" accepts your recommendation. A question that depends on another open
question in this round belongs to a later round.

**Facts are your job, decisions are theirs.** Never ask the user something you can find in the repo:
read `.factory/domain.md`, the code, the existing routes and tests yourself. Ask only what needs
their judgement.

## What a factory ticket must settle

Cover these branches before you stop. Skip the ones that clearly don't apply.

1. **Who and why**: who uses it, and what problem it solves for them.
2. **Behaviour**: what the user sees or the API returns, including empty, error and edge cases.
3. **Acceptance criteria**: 2-6 checks a test can prove. Fewer is better.
4. **Out of scope**: what this ticket must not do, so builders don't over-build.
5. **Domain rules**: anything in `.factory/domain.md` it touches (money, auth, data). Say which
   rule, and whether the ticket is allowed to change it. If it breaks a rule, say so now; intake
   would reject it anyway.
6. **Risk**: does it touch a high-risk area? That decides whether it can auto-merge.

## Finish

The grilling is done when the frontier is empty: every branch visited, nothing silently assumed.
Show the ticket and ask "file it?". On yes, file it with the tracker this repo uses:

- local tracker or no tracker set up: `forgeline do "<title>" --body "<body>"` (or `forgeline ticket`)
- GitHub / Jira / Linear: create the issue there with the factory label, or give the user the text

Ticket body format:

```
<one paragraph: who, what, why>

## Acceptance criteria
- ...

## Out of scope
- ...

Domain rules touched: <rule numbers or "none">
```
