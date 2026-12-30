# Change log

## 0.1.1-scd.1

Fork release (`scdenney/does-it-hold-up`), based on 0.1.1. Each addition is switched on by a field in the input files. Without those fields the output is the same as 0.1.1.

- List coauthored papers with their grades and reports when `card.json` sets `joint_display` to `all`. Show reviewed coauthor names under each title. Mark the output a private preview until every coauthored paper has a `joint_notice_date`. State on the scorecard, the paper pages and the PNG that the grades are the auditing author's own assessment.
- Add a [qualitative track](skills/ai-replication-audit/references/qualitative.md) for source-based papers. The three score slots stay. The first two checks become traceability and corroboration. Group the scorecard by track and keep the replication headline for the quantitative track.
- Add seven catalog rules for qualitative evidence (`source`, `quotation`, `citation`, `interview`, `document`, `chronology`, `case`), each with clean and faulty fictional tests. A qualitative design plan uses `source` as its base rule in place of `core`.
- Name the checks by track in evidence pages and errata. Allow a paper folder with a source table and no scripts to be labeled a source appendix.
- Add the optional `pixels-and-patterns` theme with embedded EB Garamond subsets (SIL Open Font License).
- Add `scripts/qual_demo.py`, a fictional qualitative audit with a misquoted source and a wrong interview count.
- Describe [reviewers from different model families](skills/ai-replication-audit/references/reviewers.md#reviewers-from-different-model-families).
- The catalog version changes, so plan digests from 0.1.1 do not carry over.

## 0.1.1

- The dashboard now follows your device’s light or dark setting. Choose Light or Dark under Display to override it. Printed scorecards and PNGs keep their white background.

## 0.1.0

- Compare preregistered and reported analyses under rigor of inference.
- Freeze the evidence before two independent reviews. A third reviewer examines only disagreements. Leave unresolved checks Open. Identify earlier audits with undocumented reviews.
- Keep the author's decisions private. A refusal covers both the finding and its proposed correction. Reopen affected questions when their evidence changes. Save navigation independently.
- Score each main claim on reproducibility, robustness and rigor of inference. Use 70 for C and 60 for D. Apply the one-point allowance to averages. Keep earlier scores with the original rubric.
- Record verified labeling errors without deducting points when the calculation reproduces exactly and the interpretation stands.
- Show plain letters and replication marks on the one-page scorecard. Link each solo result to its evidence and include coauthored work only in the collection totals.
- Start dated Markdown and PDF errata with the main findings. Identify the relevant checks for each major, minor and labeling issue. Allow tables to continue across pages.
- Preserve native scripts. Use `Replication/` for a first package and `Updated replication/` for revisions of a verified public package. Record manually checked files and technical repairs separately.
- Provide [two fictional examples](docs/VALIDATION.md#try-the-fictional-examples) and [verification steps](docs/VALIDATION.md).
