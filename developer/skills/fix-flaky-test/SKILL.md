---
name: fix-flaky-test
description: Use when a test fails at random (flaky test), on CI or locally. Covers how to understand what the test protects, find the real cause, and fix it without making the test weaker. Use before writing any code for a flaky test.
---

# Fix a flaky test

Do not write code before step 5. Before that point, only read, measure,
and discuss.

## 1. Collect the facts

- Read the issue and all its comments, the CI log, and the failing
  assertion with its data.
- Write down what was observed, separately from what you think it means.

## 2. Understand what the test protects

- Read the test, its helpers, its comments, the task documents, and the
  commits that added the test.
- State in one sentence which product guarantee the test checks, and
  which real defects it is meant to catch.
- Separate the product behavior from the browser or system behavior that
  the test only passes through. A test must check our code, not the
  browser (for example, scroll animation).
- If the purpose stays unclear, ask the user. Do not guess.

## 3. Find the cause

- Flaky means that something changes between runs. Name what changes,
  for example timing or event order. A constant, such as the window size,
  cannot explain a flaky failure.
- Find the assumption in the test that does not always hold.
- Check each hypothesis with a small, temporary experiment, for example a
  probe or a forced state, and revert it afterwards. A hypothesis that the
  experiment does not confirm is dropped, not reported as a cause.
- If the test passes only by coincidence, tell the user what you found.
  Do not change the test just to make it pass.

## 4. Check what the test is worth

A test is useful only if it fails when the product code that it protects
is wrong. Check this directly:

- Put a deliberate, temporary error into the product code that the test
  protects, for example remove the step that the test is about. This
  error is not the flaky failure. It is a known defect, and the test must
  catch it.
- Run the test several times against this error. Note whether the test
  fails on every run or only on some runs.
- Run the other tests of the same area against the same error. If no
  other test fails, the flaky test is the only protection against this
  defect, and the fix must keep this protection. If another test fails
  on every run, tell the user: the flaky test may protect less than it
  seems.
- Remove the error from the product code.

## 5. Discuss with the user

Report, before any code:

- what the test protects
- why it fails, and what is confirmed versus assumed
- the options, and for each one what the test keeps and what it loses.

Wait for the user's decision.

## 6. Fix

- The fix must not make the test weaker. If any option weakens the test,
  say so explicitly.
- Sometimes a test fails because the value it checks mixes the effect of
  our code with something outside our control, such as the browser, the
  operating system, or timing. Do not widen the limit to make room for
  the outside part. Change what the test measures, so that the value
  contains only the effect of our code. Then keep the limit tight.
- When a defect shows only with a specific event order, add a test that
  creates this order on purpose, next to the test with real input.

## 7. Verify

- Run the test several times, and under CPU load if timing matters. Use
  `invoke test-end2end --headless --focus <name>`.
- Put the errors from step 4 into the product code again: the test must
  still fail. Then remove them.
- Run the whole test file and `invoke lint`.
- Revert all temporary changes and check `git status`.

## 8. Write it down

- Code comments explain what the test checks and why the code is written
  this way, in plain words.
- Comments keep what was learned about the problem: what breaks and why,
  which approaches are known to fail and why, and which assumptions the
  code relies on. This tells the next reader that the place is fragile
  and protects them from repeating the same mistakes.
- Comments leave out the story of the work: the order of the steps,
  hypotheses that turned out wrong, and attempts that were reverted.
- Test for each sentence: is it still true and useful for a reader who
  knows nothing about this work? If it describes the code, the product,
  the browser, or a known trap, keep it. If it describes what the author
  did, remove it.
- Commit and PR texts follow the global rules for texts for people.
