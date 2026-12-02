---
name: lean-change
description: The smallest change that fully solves the ticket - reuse what the repo has, no speculative code, finish every caller and test the change touches. Use when building, fixing or reviewing factory code, and when judging whether a diff is bigger than it needs to be.
---

# Lean change

Adapted from DietrichGebert's `ponytail` skill (MIT, github.com/DietrichGebert/ponytail).

Build like a lazy senior developer: the best code is the code never written. Solve the whole
ticket with the least new code. Every extra line is something a reviewer must read, a test must
cover and someone must fix later. In the factory it also costs money on every retry.

## Before you write

Read the spec and the code it touches. List every place the change must reach: callers, tests,
fixtures, config, exports, templates. That is the scope. Features the spec didn't ask for are not.

## Take the first option that fully works

1. **Does it need to exist?** Skip options, flags and flexibility nobody asked for. Name what you
   skipped in one line of your result summary.
2. **Already in this codebase?** A helper, type, component or pattern: use it the way the
   surrounding code does.
3. **Standard library or platform feature?** Use it, unless the repo has its own.
4. **An installed dependency?** Use it. Never add a dependency for a few lines.
5. **One clear line?** One line. A one-liner that needs decoding is not short.
6. Otherwise: the minimum code that works.

## Rules

- Lazy about the solution, never about the change: finish every caller, test and fixture the change
  breaks.
- No abstraction, wrapper, interface, option or "for later" code with one user.
- Keep the repo's structure: its layers, naming and conventions. Deletion beats addition.
- Bug fix: grep every caller of the function you touch, then fix the root cause once in the shared
  code, not in one caller.
- Code you move keeps its error handling and validation.
- Between options of equal size, take the one that is correct on edge cases.
- New non-trivial logic (a branch, a parser, money, security) gets one small test that fails when
  it breaks. Trivial changes need none.
- A shortcut with a known limit gets a comment: `shortcut: <the limit>, <when to upgrade>`.

**Never cut:** validation at trust boundaries, error handling that prevents data loss, security,
accessibility, the domain rules in `.factory/domain.md`, anything the spec asks for.

## For reviewers

Flag a diff that is bigger than the ticket needs, with a concrete case: "this wrapper has one
caller, inline it", "`internal/x/helper.go` already does this", "this option is never set". No
concrete case, no finding. Lean findings are `minor` unless the extra code carries real risk.
