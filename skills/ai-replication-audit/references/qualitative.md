# The qualitative track

This track is an addition in the `scdenney/does-it-hold-up` fork. It is not part of the original protocol and has not been validated on real papers. Label it as an extension wherever its results appear, and count it apart from the replication headline.

Use it for a paper whose main claims rest on sources (documents, archives, media reports, interviews, fieldwork) and not on computed estimates. Everything else in the [protocol](PROTOCOL.md) applies unchanged: freeze the claims and their occurrences first, keep the work private, use two independent reviewers, and give the author the last word on what appears.

## Choose the track before any scoring

Fix one track per paper at inventory and record it in the scope note with the date. Set `"track": "qualitative"` in four places: the paper's entry in `card.json`, its entry in `claims.json`, its `trace-plan.json` and its handoff file. The dashboard refuses a card whose track differs from the ledger.

Choose by what carries the main claims. A survey paper that also quotes interviews stays quantitative and adds `interview` or `quotation` to the affected claim beside `core`. A source-based paper that prints a few counts is qualitative and checks those counts as occurrences. If a paper has main claims of both kinds and neither dominates, ask the author.

## The three checks

The three score slots, the point scale, the B threshold and the dot rules are those in the [scoring guide](scoring.md). Only the first two questions change.

| Slot | Check | Question | Evidence |
|---|---|---|---|
| R1 | Traceability | Can the cited evidence be recovered? | Each cited source, located and read against the paper's quotation, paraphrase, count or date |
| R2 | Corroboration | Does the claim hold against other sources? | Sources independent of those the paper cites, the strongest rival account, and disconfirming material in the paper's own sources |
| R3 | Rigor | Do the conclusions follow? | The authors' exact words compared with what the sources establish |

A claim counts as **fully supported** when all three reach B. The scorecard says "supported" for this track and "replicated" for the other. Internal keys stay `reproducibility`, `robustness` and `rigor`, and the errata tags stay R1, R2 and R3.

**Traceability.** Locate every source cited for the claim and record edition, date, page or timestamp, language and how it was obtained. Compare what the paper prints with what the source holds. A wrong page number or a slip in a quotation that leaves its meaning intact is a labeling error and costs no points, as in the original rule. A source that cannot be recovered leaves the check Open. It is never scored as a failure. A source that says something different from what the paper reports is a finding, and its weight depends on how much of the claim rested on it.

**Corroboration.** Before reading results, write down which independent sources could confirm or undercut the claim and what the strongest rival account predicts. Then look. Evidence the paper already cites cannot corroborate itself. If no independent source exists, say so and leave the check Open or score the claim on what its own sources can bear, with the limit stated.

**Rigor.** Check scope and wording: whether quoted participants are typical of the set, whether cases were chosen for their outcome, whether a sequence of events supports the causal language used, and whether the paper generalizes beyond its cases.

## Record the evidence

The [occurrence plan](evidence.md) works as it stands. Each occurrence is one place where the paper prints a quotation, a count, a date or an attribution. `printed` holds the paper's text, `original` the source as found and `maintained` the text that should stand. Use `numeric` only for counts.

For the [design checks](designs.md), a qualitative plan carries `"track": "qualitative"` and every claim needs `source` plus at least one more rule from [the catalog](../assets/designs.json).

| Rule | Use it for | Cases |
|---|---|---|
| `source` | Every main claim | `locate`, `content`, `weight` |
| `quotation` | Direct quotation or close paraphrase | `wording`, `context` |
| `citation` | A finding attributed to earlier scholarship | `attribution`, `standing` |
| `interview` | Interviews, focus groups, fieldwork | `count`, `selection`, `attribution` |
| `document` | Archival, official, legal or media documents, including translations | `provenance`, `translation` |
| `chronology` | A dated sequence or a narrative of cause and effect | `dates`, `sequence` |
| `case` | Case selection, comparison, generalization | `selection`, `rival` |

In each `pair`, give the paper's side first and the source's side second. `source.locate` takes two whole numbers, sources cited and sources retrieved. `quotation.wording` and `document.translation` take text. `interview.count` takes numbers, alone or as a vector. `chronology.dates` takes two lists of the same length. Unequal sides cannot be `verified`. Record them as `explained` or `repaired` with the effect on the claim. See the [fictional records](../scripts/test_qualitative.py).

Map checks to the slots with `dimensions`. `source` and `quotation` usually bear on reproducibility (traceability) and rigor. `case.rival` and `chronology.sequence` usually bear on robustness (corroboration) and rigor.

## Protected sources

Interview transcripts, field notes and anything gathered under an ethics protocol follow the [access rules](PROTOCOL.md#1-define-the-collection-before-looking-at-the-results) for restricted data. If AI access is not clearly permitted, keep the files out of the assistant's reach. The author checks the quotation or count personally and returns only what the protocol allows, or the check stays Open. Never copy a transcript excerpt into a report, a source table or a prompt unless the author confirms it is cleared.

For sources read in translation, compare against the original language. Record the original passage, the paper's rendering and an independent rendering. Where a term carries the argument, list the defensible alternatives.

## Deliver the paper

A qualitative paper usually has no analysis code. Build the paper folder with an empty `scripts` list, a `blocked` sentence that also appears in the README, and a source table listed under `manual` with role `support`. The table has one row per checked passage: claim, source, locator, the paper's text, the source's text and the result. The dashboard labels this folder "Source appendix". Include only sources and excerpts the author may share. Set `"track": "qualitative"` in the handoff so the errata name the checks correctly.

Run `python -B scripts/qual_demo.py <fresh-directory>` for a fictional example with a misquoted source and a wrong interview count.

In the private author questionnaire, R1 and R2 still carry their original names. Read R1 as traceability and R2 as corroboration.

## Where the idea comes from

The track applies existing proposals for transparency in qualitative research to a self-audit. Active citation asks authors to link each contested empirical claim to an excerpt of its source with a note on how the source supports the claim (Moravcsik 2010). Annotation for Transparent Inquiry builds that into digital annotations tied to archived sources (Kapiszewski and Karcher 2021). The DA-RT statement distinguishes access to data, transparency about how evidence was produced and transparency about how conclusions were drawn from it (Lupia and Elman 2014; Elman, Kapiszewski and Lupia 2018). The Qualitative Transparency Deliberations document how far these expectations can and cannot travel across research traditions, and the limits that protecting participants places on sharing (Jacobs et al. 2021). That last point is why an unrecoverable or protected source leaves a check Open here and never counts against the claim.

- Elman, Colin, Diana Kapiszewski and Arthur Lupia. 2018. "Transparent Social Inquiry: Implications for Political Science." *Annual Review of Political Science* 21: 29–47. https://doi.org/10.1146/annurev-polisci-091515-025429
- Jacobs, Alan M., Tim Büthe, et al. 2021. "The Qualitative Transparency Deliberations: Insights and Implications." *Perspectives on Politics* 19 (1): 171–208. https://doi.org/10.1017/S1537592720001164
- Kapiszewski, Diana, and Sebastian Karcher. 2021. "Empowering Transparency: Annotation for Transparent Inquiry (ATI)." *PS: Political Science & Politics* 54 (3): 473–478. https://doi.org/10.1017/S1049096521000287
- Lupia, Arthur, and Colin Elman. 2014. "Openness in Political Science: Data Access and Research Transparency." *PS: Political Science & Politics* 47 (1): 19–42. https://doi.org/10.1017/S1049096513001716
- Moravcsik, Andrew. 2010. "Active Citation: A Precondition for Replicable Qualitative Research." *PS: Political Science & Politics* 43 (1): 29–35. https://doi.org/10.1017/S1049096510990781
