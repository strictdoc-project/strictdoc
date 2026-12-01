---
name: fix-flaky-test
description: Investigate an intermittent StrictDoc test failure, typically a usually green test that fails in GitHub Actions. Find the cause and preserve the behavior the test protects.
---

# Fix a flaky test

Use the reported failure to find what the test depends on and what the
test should protect. Choose experiments that can change the diagnosis
or the fix.

## Start with the failed run

- Read the failure log, the assertion and its actual values, and any
  relevant issue discussion. Check nearby runs of the same job.
- For an old failure, compare the failed revision with the current
  test and code. Check whether a later change already addresses it.
- Separate observations from explanations. One local pass tells you
  little about an intermittent CI failure.

## Identify what the test protects

Read the test, its helpers, and the code it exercises. Use them to
form a working hypothesis about the expected product behavior.
State which defect the failing step should catch. Consult comments
and history when they help explain the scenario.

If the test and code suggest different expectations and the choice
affects the fix, bring the concrete disagreement and a recommendation
to the user.

## Find the assumption that fails

Trace the actions and checks before the failure. Ask two questions:

- What else can satisfy each wait? Text in an open editor can match
  before the server applies the save. A selector can also match an
  element from the previous render.
- What can change between the check and the next action? A helper can
  scroll or move focus. The page can also update after an async response.

Follow the evidence to the test, its helpers, the product, or the test
environment. A CI resource failure can interrupt a feature test even
when the feature works.

## Test the explanation

Choose an experiment that distinguishes the suspected cause from
plausible alternatives:

- Record a timeline of the relevant events and test actions when the
  order is unclear.
- Use a controlled delay to force the suspected event order. Check that
  the experiment actually changes that order.
- Try CPU load when the failure may depend on how the system behaves
  under load.

When possible, reproduce the reported symptom. Compare the original
test and the proposed fix under the same conditions. If a local
experiment confirms the mechanism but the CI trigger remains unknown,
report the two findings separately.

If the test may pass in the wrong state or the proposed fix changes
the evidence the test uses, check what the current test catches before
editing it. When practical, introduce the target defect temporarily
and check whether the intended assertion fails. If the test passes,
report the coverage gap alongside the flaky failure.

Keep probes and experimental changes temporary. Isolate deliberate
product changes if other work uses the checkout. Remove only the
temporary changes you introduced.

## Choose and apply the fix

If the user asked for a fix and the diagnosis points to one clear
change in scope, make it if the test can still catch the target defect.

Ask for a decision if the fix changes the product guarantee, could hide
a product defect, or the original test misses the defect it should
catch. Ask also if the expected behavior is unclear or the available
fixes have meaningful tradeoffs. Explain what you observed and
recommend what to change. Apply the agreed changes.

Fix a shared helper when the helper fails to deliver the state its
callers expect. Fix the order of calls in the test when the helpers
work as intended and the scenario uses them in the wrong order. For
async work, wait for the state the next step needs.

Do not widen the tolerance to absorb browser or system variation.
Measure the behavior the product guarantees.

For example, a lazy-loading test can scroll until the target chunk
loads or the page reaches the edge. A guard for stalled scrolling can
help the test fail with a clear diagnosis. If the test checks that a
visible node stays in place, measure the node's position.

Keep the assertion tied to the guarantee. Prefer a wait for the
required state over a longer timeout or a retry.

## Verify the fix and the test

- Run the focused test using the project's test instructions. Reuse
  the conditions that exposed the failure when practical. Check that
  the test reaches and passes the intended assertion.
- Check that the fixed test catches the relevant product defect.
  If you used a mutation before the fix, repeat it and confirm that
  the intended assertion fails.
- If several changes address the same failure and their effects are
  unclear, test the changes separately under the conditions that
  exposed the failure.
- If a shared helper changed, run affected tests that use it directly
  or through other helpers. Run the relevant nearby scenarios and the
  checks required by the Developer Guide.
- Remove temporary changes and review the final diff. Report the
  checks that ran and any limits on what they establish.

Keep useful existing comments. Explain any subtle dependency the fix
relies on, such as why closing an editor does not establish that the
server applied a save.
