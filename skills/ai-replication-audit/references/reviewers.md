# Two independent reviews and a third for disagreements

For each new full audit, run two reviewers in parallel in separate contexts. Give both the same frozen plan, original material, permitted outputs, evidence and rubric. Each independently checks every main claim on reproducibility, robustness and rigor. Each also checks the consequential calculations, proposed repairs, and at least one apparently favorable result when available. Record any starting inputs that were shared. Independence here refers to the judgments. A shared computation remains one computation.

Keep each initial review private until both are complete. Withhold the other review, prior grades, desired narrative and author preferences. Give reviewers access only to materials permitted for their role. Label AI roles, models and shared inputs accurately. If two independent reviews cannot be obtained, mark the review incomplete and identify the missing check. For a targeted simulation, review only the specified decision and label the scope. Leave existing audits and scores intact.

When the study has a preregistration, both reviewers check the [original plan against the reported analyses](PROTOCOL.md#rigor-of-inference), including any consequential omissions.

Each reviewer independently identifies the most consequential test the plan may have omitted or explains why the existing tests suffice. Check the suitability of each benchmark and the reasons for treating any unresolved evidence as immaterial. Record this reasoning in `missing_test`. Also enter each concern in the relevant judgment or issue so a concern raised by only one reviewer goes to the third. Keep a judgment open when missing evidence could change it. An unresolved question alone establishes no error.

## Transfer the right identifiers

Complete the [design checks](designs.md#after-checking) and validate the returned values before either reviewer starts. Copy the three values under `review_inputs` into each initial review. `plan_sha256` identifies the occurrence plan in `plan.json`, `checks_sha256` identifies the actual returns in `checks.json` and `trace_sha256` identifies the completed design checks in `trace.json`. The top-level `plan_sha256` in the design checker identifies the separate design plan and belongs in `trace.json` only.

If any input changes, keep the previous round, identify which claims need another look and repeat those checks. Both reviewers must confirm the new evidence. Preserve the dated reasons for carrying forward unchanged judgments. Send any remaining disputes for adjudication against the new pair of reviews. Never copy fresh identifiers into old judgments to bypass a recheck.

## Compare the findings

Use the same claim, occurrence and issue IDs. Agree on concise interpretation codes in advance where possible. After both reviews are saved, match equivalent labels by source passage and substance. Keep the unedited originals and a crosswalk in the private record. Distinct interpretations, methods, estimates or corrections that could change the decision need distinct codes even if the scores match. A concern raised once goes to the third reviewer. Never drop it for lack of a second vote.

For a full audit, save each review as UTF-8 JSON in the private workspace. Each record has the frozen `paper`, `plan_sha256` from `scripts/check_record.py freeze`, a distinct `reviewer` ID, `judgments` and `issues`. Record the date, role, calculation, alternative interpretation and rationale in the supporting evidence. Example for a one-claim study:

```json
{
  "paper": "P001",
  "plan_sha256": "replace-with-the-frozen-plan-digest",
  "checks_sha256": "replace-with-the-returned-evidence-digest",
  "trace_sha256": "replace-with-the-completed-trace-digest",
  "reviewer": "A",
  "missing_test": "The estimates cover the sampled areas only. The plan already checks both population and equal-area weights.",
  "judgments": {
    "C1/reproducibility": {"points": 100, "interpretation": "caption", "evidence": "Both runs reproduce the eight-point gap in Table 1. Only the caption needs correction."},
    "C1/robustness": {"points": 100, "interpretation": "stable", "evidence": "The equal-area gap is 8.17 points."},
    "C1/rigor": {"points": 100, "interpretation": "sample", "evidence": "The text limits the comparison to the two surveyed groups."}
  },
  "issues": {
    "O3-caption": {"severity": "Labeling error", "affects": ["C1/reproducibility"], "interpretation": "eight-points", "evidence": "Appendix A, caption. Correct seven to eight."}
  }
}
```

Use the [rubric](scoring.md) or `null` for an open check. Use an empty object when there are no issues. Severity is `Labeling error`, `Minor issue` or `Major issue`. For every issue, list the affected claim and check pairs in `affects`. A secondary issue that cannot affect any main judgment may use `"affects": []` with a specific `scope_reason`. Every major issue must identify an affected judgment.

Keep the [design records](designs.md) and `checks.json` beside `plan.json`. For a resumed design append `--previous-design prior/trace-plan.json` and include `previous_design` in the paper's ledger entry, relative to the ledger. Run from the skill folder using the paths to the private records.

```sh
python -B scripts/reconcile_reviews.py plan.json a.json b.json
```

Save the private JSON output. Exit 1 requests adjudication. Exit 2 means invalid input. Exit 0 means reconciliation is complete, possibly with open questions. The tool compares judgments and issue codes, preserves both evidence accounts and checks coverage. Compare both `missing_test` answers and rationales yourself. The tool cannot detect a disagreement expressed only in prose. Review IDs and file checks cannot prove independence.

## Resolve only disputed items

Give a third reviewer only the disputed items, their source context, the relevant alternatives and both rationales. Have them check the original evidence, repeat the decisive calculation where feasible, and explain why one interpretation fits better or why neither does. A third reviewer may retain a single verified concern or correct both readers. Never average votes or points. If evidence cannot distinguish the readings, leave that check open. Keep the author’s response separate.

The third file carries `paper`, `plan_sha256`, a new `reviewer` ID, `reviews_sha256` from the comparison and a `decisions` object keyed by exactly the listed disputes. For example, one decision might be:

```json
{
  "issue/O3-caption": {
    "disposition": "first",
    "reason": "The difference is eight percentage points. Only the caption needs correction.",
    "evidence": "Table 1 reports 58% and 50%. Appendix A reports a seven-point gap."
  }
}
```

Use `first`, `second`, `open` or `revise`. Use `dismiss` only for an issue the evidence does not support. For `revise`, add a `replacement` with `interpretation` and either `points` for a judgment or `severity` and `affects` for an issue. The same rules on scope apply to replacement issues. An `open` issue keeps every check identified by either reviewer in `affects` open. Their original judgments remain visible in the private record. A dismissal leaves those grades alone. A concern that matters only for a secondary result remains documented even if no main judgment changes.

Run the same command with `--third c.json`. Preserve the comparison beside the three records and check every final disposition against the evidence. Transfer the reconciled results to the private ledger before author review. For each new full audit, add `"reviews": ["P001/a.json", "P001/b.json"]` beside the paper’s `plan` in `claims.json`. Append `"P001/c.json"` only for disputes. Use paths relative to the ledger. The scoring command repeats reconciliation and checks every linked score. A check left open has a `null` score. The commands change no scores or author decisions. If later evidence changes a judgment, reopen only the affected items and keep the original round.

## Reviewers from different model families

This section is a [fork addition](fork.md). Two reviewers from one model family share training and tend to share blind spots. Where the material may leave the machine, draw the two reviewers from different vendors and give disputes to a third. Record the arrangement per paper before the first review, in the private inventory, as `ai_access`.

| `ai_access` | Reviewer A | Reviewer B | Third, for disputes |
|---|---|---|---|
| `public` | Model from vendor 1 | Model from vendor 2 | Model from vendor 3 |
| `single-vendor` | One model, first context | Same vendor, separate context | Same vendor, a different model where one exists |

Use `public` only when every file the reviewers need is already public or cleared for each vendor's terms. Check the [access rules](PROTOCOL.md#1-define-the-collection-before-looking-at-the-results) for each vendor separately. Permission to use one hosted model says nothing about another. If any input is restricted or unclear, use `single-vendor` with the vendor the agreement covers, or keep the files away from hosted models altogether.

Give each reviewer the same frozen plan, evidence and rubric, in a fresh context with no access to the other review. Run an outside reviewer read-only. Ask it for the review JSON only and save it yourself as `a.json`, `b.json` or `c.json`. `reconcile_reviews.py` compares the files as before and does not care which model wrote them.

State the models and the arrangement in each paper's `roles`, for example "Reviewer A: vendor 1 model. Reviewer B: vendor 2 model. Disputes: vendor 3 model." Label a `single-vendor` review as same-family review. Different vendors make shared errors less likely. They do not make the reviews independent of the shared inputs, and a shared computation remains one computation.
