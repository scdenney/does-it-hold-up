# What this fork adds

This is `scdenney/does-it-hold-up`, a fork of Alexander Kustov's [Does It Hold Up?](https://github.com/alexkustov/does-it-hold-up). The algorithm, the grading scale, the dot rules, the reviewer comparison, the author questionnaire and the errata and package formats are his and are unchanged. Every addition below is switched on by a field in the input files. With those fields absent, the tool behaves as the original and the original tests pass.

## Listing joint work

The original shows coauthored papers only inside an aggregate. Some authors have little or no solo work and choose to show every paper. Set `"joint_display": "all"` at the top of `card.json` to list coauthored papers with their grades and reports. Use it only for the author's own self-audit. It cannot be combined with `review`.

Each coauthored paper then takes two optional fields.

- `coauthors` is the short form shown under the title, such as `"with Ward and Green"`. Use reviewed text.
- `joint_notice_date` is the ISO date on which the author told the coauthors about the audit of that paper.

Until every coauthored paper has a notice date, the masthead reads "Private preview" and the scope says coauthors have not been informed. Do not export a preview. The scorecard, each joint paper's page and the PNG state that the grades are the auditing author's own assessment and that no coauthor has endorsed them. Give each joint paper its full entry in `links.json`, including optional `authors` for the byline on its page.

Errata on a joint paper are statements about joint work. Have the author read each one with that in mind before it leaves the private folder, and never contact a coauthor through this workflow.

With `joint_display`, papers appear in one listed group per [track](qualitative.md). The headline counts the quantitative track. A collection with a qualitative paper and hidden coauthored papers is refused, because the aggregate would mix the two methods.

## Theme

Set `"theme": "pixels-and-patterns"` at the top of `card.json` for the Obangsaek palette, EB Garamond headings and an Avenir Next text stack. Cobalt marks a full result and ochre a shortfall. Status is always carried by shape as well as color. Screens use the warm paper ground, with a dark variant. Print and the PNG stay on white.

The two EB Garamond subsets in `assets/fonts/` are embedded in the page as data, so the export still opens offline with no external request. They are licensed under the SIL Open Font License. The PNG uses Avenir Next where the system has it and falls back to the original font list elsewhere. The Venn mark and the Popular by Design logo are used as supplied.

## Reviewers from different vendors

See [the reviewer guide](reviewers.md#reviewers-from-different-model-families).

## Credit

Outputs that use any addition carry a line naming this fork above the original tool's line. Keep both.
