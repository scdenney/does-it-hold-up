"""Checks for the fork's additions: listed joint work, tracks and the theme. Fictional inputs only."""
from copy import deepcopy
from html import escape
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

import render_card
from card_data import FORK_URL, JOINT_NOTICE, QUAL_NOTE, checked, scorecard_groups
from dashboard import html
from demo import ASSETS
from qual_demo import example as qualitative_example
from render_card import render
from score_points import private_summary, score

PLAIN = json.loads((ASSETS / "example_card.json").read_text(encoding="utf-8"))


def claims(*points):
    return [dict(code=f"C{i}", main=True, points=list(p)) for i, p in enumerate(points, 1)]


def card(**extra):
    """Two tracks, with solo and joint papers in each."""
    papers = [
        dict(year="2026", name="Transit survey", abbrev="JTS", authorship="coauthored",
             coauthors="with Lee and Okafor", joint_notice_date="2026-12-20",
             claims=claims((100, 90, 80), (90, 80, 60))),
        dict(year="2023", name="Solo panel study", abbrev="QJP", authorship="solo",
             claims=claims((100, 100, 95))),
        dict(year="2019", name="Archive of a border town", abbrev="CAS", authorship="coauthored",
             track="qualitative", coauthors="with Moreno", joint_notice_date="2026-12-20",
             claims=claims((90, 80, 80), (70, 80, 80))),
    ]
    return dict(scope="Fictional example", date="2026-12-24", version=PLAIN["version"],
                author="A. Researcher", joint_display="all", papers=papers, **extra)


def inputs(data):
    """Links and reviewed scores for every paper, as the ledger would supply them."""
    links, evidence = {}, {}
    for n, p in enumerate(data["papers"], 1):
        key = f"P{n:03d}"
        detail = {c["code"]: dict(name=f"Fictional claim {c['code']}.", reasons=["One.", "Two.", "Three."])
                  for c in p["claims"]}
        links[p["year"] + " " + p["name"]] = dict(id=key, roles="Fictional example.",
                                                  report=f"Audit/{key}/index.html", claims=detail)
        summary = dict(score(dict(p, id=key)), authorship=p["authorship"], review_mode="demo",
                       review_status="Fictional demonstration")
        if "track" in p:
            summary["track"] = p["track"]
        evidence[key] = ({c["code"]: c["points"] for c in p["claims"]}, summary)
    return links, evidence


def page(data):
    return html(data, *inputs(data))


class ForkTests(unittest.TestCase):
    def test_original_output_carries_none_of_the_additions(self):
        doc = page(deepcopy(PLAIN))
        _, alt = render(deepcopy(PLAIN))
        for text in (FORK_URL, FORK_URL[8:], "font-src", "trackList", "Fork additions", JOINT_NOTICE,
                     escape(JOINT_NOTICE)):
            self.assertNotIn(text, doc)
            self.assertNotIn(text, alt)

    def test_joint_display_lists_coauthored_papers(self):
        data = card()
        doc = page(data)
        _, alt = render(data)
        for text in ("Transit survey", "with Lee and Okafor", "Archive of a border town", escape(JOINT_NOTICE),
                     "Coauthors were informed on 2026-12-20."):
            self.assertIn(text, doc)
        for text in ("Transit survey with Lee and Okafor", JOINT_NOTICE, FORK_URL):
            self.assertIn(text, alt)
        self.assertNotIn("Private preview", doc + alt)
        # Without the field, the same joint papers stay behind an aggregate.
        hidden = {k: v for k, v in data.items() if k != "joint_display"}
        hidden["papers"] = [{k: v for k, v in p.items() if k not in ("coauthors", "joint_notice_date", "track")}
                            for p in data["papers"]]
        self.assertNotIn("Transit survey", page(hidden))

    def test_missing_notice_date_marks_a_private_preview(self):
        data = card()
        del data["papers"][0]["joint_notice_date"]
        doc = page(data)
        self.assertIn("Private preview · ", doc)
        self.assertIn("Coauthors have not yet been informed.", doc)
        self.assertIn("Private preview", render(data)[1])

    def test_fork_fields_are_validated(self):
        def broken(change):
            data = card()
            change(data)
            return data
        cases = (
            (lambda d: d.update(review="external-pilot"), "own self-audit"),
            (lambda d: d.update(theme="neon"), "Unknown theme"),
            (lambda d: d["papers"][0].update(track="mixed"), "quantitative"),
            (lambda d: d["papers"][0].update(joint_notice_date="20 December"), "Invalid isoformat"),
            (lambda d: d["papers"][1].update(coauthors="with Park"), "coauthored papers"),
            (lambda d: d.pop("joint_display"), "coauthored papers"),
        )
        for change, message in cases:
            with self.subTest(message):
                self.assertRaisesRegex(ValueError, message, checked, broken(change))
        mixed = card()
        del mixed["joint_display"]
        for p in mixed["papers"]:
            p.pop("coauthors", None)
            p.pop("joint_notice_date", None)
        self.assertRaisesRegex(ValueError, "List every paper", checked, mixed)

    def test_tracks_are_counted_apart(self):
        data = card()
        rows = checked(data)
        _, groups = scorecard_groups(data, rows)
        self.assertEqual([g["label"] for g in groups], ["Quantitative", "Qualitative"])
        self.assertEqual(groups[0]["headline"], "2 of 3 claims fully replicated across 2 papers")
        self.assertEqual(groups[1]["headline"], "1 of 2 claims fully supported in 1 paper")
        doc = page(data)
        for text in ("Traceability", "Corroboration", QUAL_NOTE, 'id="trackList-quantitative"',
                     'id="trackList-qualitative"'):
            self.assertIn(text, doc)
        self.assertEqual(doc.count('class="replicationHeadline"'), 1)
        alt = render(data)[1]
        self.assertIn("Qualitative track. 1 of 2 claims fully supported in 1 paper.", alt)
        self.assertIn("Traceability B", alt)
        # A list of quantitative papers alone keeps the original group name.
        data["papers"] = data["papers"][:2]
        self.assertEqual([g["label"] for g in scorecard_groups(data, checked(data))[1]], ["All papers"])

    def test_ledger_and_card_must_agree_on_the_track(self):
        data = card()
        links, evidence = inputs(data)
        evidence["P003"][1]["track"] = "quantitative"
        self.assertRaisesRegex(ValueError, "Reconcile the track", html, data, links, evidence)

    def test_theme_changes_the_look_and_nothing_else(self):
        plain, themed = card(), card(theme="pixels-and-patterns")
        before = (render_card.INK, render_card.OLIVE, render_card.RUST)
        image, alt = render(themed)
        self.assertEqual((render_card.INK, render_card.OLIVE, render_card.RUST), before)
        self.assertEqual(alt, render(plain)[1])
        cobalt = (0x1F, 0x4E, 0x9B)
        colors = {c for _, c in image.convert("RGB").getcolors(1 << 24)}
        self.assertIn(cobalt, colors)
        self.assertNotIn(cobalt, {c for _, c in render(plain)[0].convert("RGB").getcolors(1 << 24)})
        doc = page(themed)
        for text in ("font-src data:", "data:font/woff2;base64,", "#1f4e9b"):
            self.assertIn(text, doc)
        self.assertNotIn("%%EBG", doc)
        self.assertNotIn("font-src", page(plain))

    def test_bundled_fonts_are_small_subsets_with_their_license(self):
        fonts = ASSETS / "fonts"
        for name in ("EBGaramond-Regular.woff2", "EBGaramond-SemiBold.woff2"):
            self.assertLess((fonts / name).stat().st_size, 40_000)
        self.assertIn("SIL OPEN FONT LICENSE Version 1.1", (fonts / "OFL.txt").read_text(encoding="utf-8"))

    def test_qualitative_demo_builds_every_deliverable(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp).resolve() / "demo"
            qualitative_example(out)
            doc = (out / "index.html").read_text(encoding="utf-8")
            for text in ("Traceability", "Partially supported", "Source appendix", "Harbor closure"):
                self.assertIn(text, doc)
            errata = (out / "Papers/P001/Errata.md").read_text(encoding="utf-8")
            self.assertIn("**Traceability** · Can the cited evidence be found", errata)
            self.assertNotIn("Reproducibility", errata)
            self.assertIn("Source as found", (out / "Audit/P001/index.html").read_text(encoding="utf-8"))
            self.assertTrue((out / "Papers/P001/Replication/sources.csv").is_file())
            with Image.open(out / "scorecard.png") as png:
                self.assertIn("Half circle = Partially supported", png.text["Description"])
            summary = private_summary(out / "Internal/ledger/claims.json")
            self.assertIn("fully supported", summary["qualitative"]["title"])
            self.assertNotIn("quantitative", summary)

    def test_fixtures_carry_the_release_version(self):
        version = (ASSETS.parent / "VERSION").read_text(encoding="utf-8").strip()
        fixture = json.loads((ASSETS / "qual_example_card.json").read_text(encoding="utf-8"))
        self.assertEqual(fixture["version"], version)


if __name__ == "__main__":
    unittest.main()
