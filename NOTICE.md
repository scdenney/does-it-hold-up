# Method credits

*Does It Hold Up?* is an independent author-led audit. The [audit algorithm](skills/ai-replication-audit/ALGORITHM.md) groups its sources by the sections they inform and identifies the project’s own choices. Credit the sources alongside an adapted protocol. Their authors and organizations have not endorsed these scores.

- [ReproAI Prep](https://github.com/reproai/reproai), by Leo Yang Yang and Yiqing Xu, is [MIT licensed](https://github.com/reproai/reproai/blob/main/LICENSE). Its package inventory, output maps, repairs on a copy and repeated runs informed our [package checks](skills/ai-replication-audit/references/package-check.md). We wrote these checks independently. This project does not bundle, install or invoke ReproAI.
- [Yiqing Xu and Leo Yang Yang, *Scaling Reproducibility* (2026)](https://arxiv.org/abs/2602.16733) informs our separation of execution and verification, precision matching, independent calculations, bounded repairs and reusable design tests. Here the unit is a distinct main claim. We include its figures, labels, uncertainty and wording. Their study's coefficient match rates answer a different question.
- The [Institute for Replication's Forensic System](https://github.com/I4Replication/AI-audit-protocol/tree/00501a78195bf033a79485b167560c1fc961b2f2) and its [robustness framework](https://www.i4replication.org/blog/reproducibility-and-robustness-in-development-economics) inform the evidence checks and challenges to findings. The adaptation uses private review, separate inference judgments and claim scores. See the [source citation instructions](https://github.com/I4Replication/AI-audit-protocol#how-to-cite) and [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- [Alexander Coppock, Active Maintenance](https://active-maintenance-aec.github.io/guide/) informs the published-location inventory, historical and maintained runs, independent checks and correction records. The protocol asks reviewers to trace each main claim through the paper and appendix and record incidental findings separately. Reports explain which results remain unchecked and why that matters.
- The package documentation follows the [Social Science Data Editors' README guide](https://social-science-data-editors.github.io/template_README/). Further methodological sources appear in the [protocol](skills/ai-replication-audit/references/PROTOCOL.md).

The [MIT license](LICENSE) applies to original software in this project. Preserve the source credits and applicable terms for adapted material.

## Fork additions

This copy is the `scdenney/does-it-hold-up` fork of [Alexander Kustov's Does It Hold Up?](https://github.com/alexkustov/does-it-hold-up). The method, scoring and tooling are his. The fork adds an option to list coauthored papers, a qualitative track and a display theme. See [what the fork adds](skills/ai-replication-audit/references/fork.md). Neither Alexander Kustov nor Popular by Design has reviewed or endorsed these additions.

- The qualitative track draws on active citation (Moravcsik 2010), Annotation for Transparent Inquiry (Kapiszewski and Karcher 2021), the DA-RT statement (Lupia and Elman 2014) and the Qualitative Transparency Deliberations (Jacobs et al. 2021). Full references are in [the track guide](skills/ai-replication-audit/references/qualitative.md#where-the-idea-comes-from). Their authors have not endorsed it.
- The theme embeds subsets of [EB Garamond](https://github.com/octaviopardo/EBGaramond12), copyright 2017 The EB Garamond Project Authors, under the [SIL Open Font License 1.1](skills/ai-replication-audit/assets/fonts/OFL.txt).

## Scorecard logos

You may reproduce the Does It Hold Up? Venn diagram and Popular by Design logo in copies of the template and in the scorecards and dashboards it generates. The logos imply no endorsement. All other uses are reserved.
