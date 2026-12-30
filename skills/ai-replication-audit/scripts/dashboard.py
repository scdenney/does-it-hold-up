"""Build a private scorecard, linked paper pages and PNG from verified evidence."""
import argparse
from html import escape
from io import BytesIO
from itertools import product
import json
from pathlib import Path
import re

from card_data import (JOINT_NOTICE, PREVIEW, QUAL_NOTE, check, check_public_text, checked, forked,
                       joint, labels_for, paper_rows, preview, track, tracked)
from check_package import checked_root
from check_record import render as evidence_page
from disclosure import check_text, for_readers, saved_papers
from check_trace import distinct, local_file, need, read, regular_file, text
from paper_pages import (ASSETS, anchor, catalogue, controls, handoff_links, header, list_title, paper_page,
                         scorecard, uri)
from render_card import ImageTooTall, render, save_card, save_png
from score_points import grade, reviewed
from export_paper import eligible
from receipts import receipt, snapshot


def prepare(rows, links, evidence, records=None, out=None, *, pilot=False, ledger=None, pending=None, metadata=None,
            listed=False):
    """Reconcile every ID and score before creating any output. Keep joint titles private by default."""
    need(set(links) == {p["year"] + " " + p["name"] for p, _ in rows},
         "Every paper needs its own reviewed evidence link")
    need(distinct([entry["id"] for entry in links.values()]) == set(evidence),
         "Reconcile every paper with the reviewed ledger")
    pages, reports, handoffs = [], set(), set()
    private = set()
    saved = saved_papers(ledger.parent) if ledger is not None and not pilot else set()
    for p, _ in rows:
        entry = links[p["year"] + " " + p["name"]]
        key = entry["id"]
        points, source = evidence[key]
        need(points == {c["code"]: c["points"] for c in p["claims"]},
             "Dashboard claims or scores differ from the reviewed ledger")
        need(source.get("authorship", p["authorship"]) == p["authorship"],
             "Reconcile authorship with the reviewed ledger")
        need(source.get("track", track(p)) == track(p), "Reconcile the track with the reviewed ledger")
        if not pilot and p["authorship"] == "coauthored" and not listed:
            continue
        check(entry, ("id", "roles", "report", "claims"),
              ("lead", "intro", "setting", "title", "journal", "doi", "handoff",
               "package_kind", "package", "notes", "scope", "review", "authors"))
        need(isinstance(entry.get("notes", []), list), "Supply a list of paper notes.")
        need(all(text(value) or (k == "doi" and value == "") for k, value in entry.items() if k not in ("claims", "notes", "review")),
             "Use reviewed text for the paper description, evidence paths and review roles.")
        need(set(entry["claims"]) == set(points), "Each main result needs a matching explanation")
        record = records[key] if records is not None else {}
        reviewed_entry = "review" in entry
        if key in saved:
            need(isinstance(entry.get("review"), dict) and entry["review"].get("path") == "author/index.html",
                 "Map the saved author review before preparing this report")
        if reviewed_entry:
            need(not pilot and ledger is not None and pending is not None,
                 "Use build with the saved author review and full ledger")
            need("package" not in entry, "Use a reviewed paper folder instead of an unverified ZIP")
            spec = entry["review"]
            questionnaire = local_file(ledger.parent, spec["path"], ".html")
            frozen = snapshot(questionnaire)
            entry, record = for_readers(entry, record, ledger.parent, p, collection=private)
        if source.get("review_mode") in ("historical", "demo"):
            entry = dict(entry, roles=source["review_status"] + " · " + entry["roles"])
        paths = [(entry["report"], ".html")]
        need("package_kind" not in entry or "handoff" in entry, "Link the package folder before giving its kind")
        if "handoff" in entry:
            folder = entry["handoff"]
            need(re.fullmatch(r"Papers/[\w. -]+", folder) and folder.casefold() not in handoffs,
                 "Use a separate Papers/<ID> folder for each finished paper.")
            need(not entry["report"].casefold().startswith("papers/"),
                 "Keep evidence reports outside the finished paper folders.")
            handoffs.add(folder.casefold())
            if reviewed_entry:
                selection = dict(paper=key, title=entry["title"], doi=entry.get("doi", ""),
                                 review=spec["path"], revision=spec["revision"])
                receipt(questionnaire, frozen, out / folder, key, spec["revision"],
                        entry.get("package_kind", "updated"), eligible(selection, ledger.parent),
                        as_of=metadata["date"])
            paths.extend((folder + "/" + name, Path(name).suffix)
                         for name in (*handoff_links(entry), "Errata.md"))
        if "package" in entry:
            paths.append((entry["package"], ".zip"))
        for path, suffix in paths:
            need(path.endswith(suffix) and all(re.fullmatch(r"[\w. -]+", part)
                 and not part.endswith((" ", ".")) for part in path.split("/")),
                 "Use a reviewed relative path inside the output folder")
            if out is not None:
                if reviewed_entry and suffix == ".html":
                    target = (out / path).absolute()
                    checked_root(target.parent)
                    need(target.parent.is_dir() and target != (out / "index.html").absolute()
                         and target not in reports and not target.exists() and not target.is_symlink(),
                         "Choose a fresh evidence path for each reviewed report")
                    reports.add(target)
                    reviewed_target = target
                    continue
                verified_path = local_file(out, path, suffix)
                if suffix == ".html":
                    need(verified_path not in reports, "Use a separate evidence report for each paper")
                    reports.add(verified_path)
        if reviewed_entry:
            need(frozen == snapshot(questionnaire), "Review changed while preparing the dashboard")
        token = anchor(key)
        items = []
        for claim in p["claims"]:
            code = claim["code"]
            detail = entry["claims"][code]
            check(detail, ("name", "reasons"), ("description", "quote", "location", "estimates"))
            reasons = detail["reasons"]
            need(isinstance(reasons, list) and len(reasons) == 3 and all(map(text, reasons))
                 and all(text(v) for k, v in detail.items() if k not in ("reasons", "estimates")),
                 "Supply a result name and one explanation per question")
            items.append(dict(detail, code=code, points=points[code], target=token + "-" + anchor(code)[6:]))
        if reviewed_entry:
            report = dict(record, paper=entry["title"], scope=entry.get("scope", record["scope"]))
            pending[reviewed_target] = evidence_page(
                report, reader=True, audit_date=metadata["date"], version=metadata["version"],
                track=track(p)
            ) + reader_reasons(entry, items, labels_for(p)[0][:3])
        pages.append(dict(paper=p, entry=entry, id=token, items=items, summary=source,
                          record=record))
    if private:
        # All papers must have supplied their decisions before checking any page.
        # Scan only the filtered entries and visible papers, never hidden titles.
        check_text(private, {k: v for k, v in metadata.items() if k != "papers"})
        for page in pages:
            check_text(private, (page["entry"], page["paper"], page["record"]))
    return pages


def reader_reasons(entry, items, labels=("Reproducibility", "Robustness", "Rigor")):
    """Show the same reviewed explanations and letters without private reviewer text or points."""
    lines = ["<h2>Assessment by claim</h2>", "<p>" + escape(entry["roles"]) + "</p>"]
    for item in items:
        lines.append("<h3>" + escape(item["code"] + " · " + item["name"]) + "</h3>")
        if item.get("location"):
            lines.append("<p>" + escape(item["location"]) + "</p>")
        for label, score, reason in zip(labels, item["points"], item["reasons"]):
            lines.append(f"<p><b>{label} · {grade(score)}</b> {escape(reason)}</p>")
    return "".join(lines)


def document(data, rows, pages, images):
    pilot = data.get('review') == 'external-pilot'
    panel = controls(len(pages), 0 < len(pages) < len(rows), pilot=pilot,
                     titles="Titles" if joint(data) else "Solo titles")
    content = header(data) + scorecard(data, rows, pages)
    notice = "" if pilot else ("<p>The author has the final say on which findings and corrections appear. "
                               "Grades reflect all assessed main claims.</p>")
    if len(pages) > 1:
        content += catalogue(pages, pilot=pilot, title=list_title(data), fork=forked(data))
    content += "".join(paper_page(page, pages, data) for page in pages)
    content += f"""<section id="method" class="view" data-name="How the grades work" hidden>
    <nav><a href="#scorecard">← Scorecard</a></nav><h1>How the grades work</h1>{notice}
    <p>Each selected claim has equal weight within its paper. Each paper has equal weight in the average.
    The overall grade uses the mean of the three unrounded scores.</p>
    <p>A begins at 95, A− at 90, B at 80, C at 70 and D at 60. Lower scores earn F.
    An average within one point of a cutoff earns the higher grade. Individual checks receive no allowance.</p>
    <p>A solid dot means all three checks reached B or better. A split dot means at least one fell short.
    A zero on any check means the result did not replicate. A dotted circle marks an open check.
    An average stays open while evidence is missing.</p>{fork_notes(data, rows)}</section>"""
    ids = re.findall(r'\bid="([^"]+)"', content)
    check_public_text(content)
    need(len(ids) == len(set(ids)), "Repeated dashboard ID")
    need(set(re.findall(r'href="#([^"]+)"', content)) <= set(ids), "Unresolved dashboard link")
    css = (ASSETS / "dashboard.css").read_text(encoding="utf-8")
    if tracked(data, rows):
        css += (ASSETS / "fork.css").read_text(encoding="utf-8")
    theme = (ASSETS / "dashboard-theme.css").read_text(encoding="utf-8")
    fonts = ""
    if data.get("theme"):
        css, theme, fonts = themed_styles(css, theme)
    js = "\n".join((ASSETS / name).read_text(encoding="utf-8")
                   for name in ("dashboard.js", "dashboard-theme.js"))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="date" content="{escape(data['date'])}">
<meta name="robots" content="noindex,nofollow"><meta name="referrer" content="no-referrer">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:;{fonts} base-uri 'none'; form-action 'none'">
<title>Does It Hold Up? · Scorecard</title><style>{css}</style>
<style id="dashboard-theme" media="screen">{theme}</style></head>
<body>{panel}<main>{content}</main><script type="application/json" id="images">{json.dumps(images)}</script>
<script>{js}</script></body></html>"""


def themed_styles(css, theme):
    """Append the Pixels and Patterns sheets. The fonts travel inside the page, so it still opens offline."""
    sheet = (ASSETS / "theme-pnp.css").read_text(encoding="utf-8")
    for mark, name in (("%%EBG_REGULAR%%", "Regular"), ("%%EBG_SEMIBOLD%%", "SemiBold")):
        sheet = sheet.replace(mark, uri((ASSETS / f"fonts/EBGaramond-{name}.woff2").read_bytes(), "font/woff2"))
    dark = (ASSETS / "theme-pnp-dark.css").read_text(encoding="utf-8")
    return css + sheet, theme + dark, " font-src data:;"


def fork_notes(data, rows):
    """Explain the fork's two display choices only where they apply."""
    notes = ""
    if any(track(p) == "qualitative" for p, _ in rows):
        notes += ("<p>" + escape(QUAL_NOTE) + " Traceability asks whether the cited evidence can be "
                  "recovered and says what the paper reports. Corroboration asks whether the claim "
                  "holds against other sources and readings. The grades and the B threshold are the same.</p>")
    if joint(data):
        notes += "<p>" + escape(JOINT_NOTICE) + "</p>"
    return notes


def view(data, rows, solo):
    """Limit exports only after the entire extract and ledger have reconciled."""
    if not solo:
        return data, rows
    subset, _ = paper_rows(data, rows, solo=True)
    return dict(data, papers=[p for p, _ in subset]), subset


def labeled(data, rows, links, evidence):
    """The distribution cannot silently present an earlier record as a current review."""
    modes = {evidence[links[p["year"] + " " + p["name"]]["id"]][1].get("review_mode") for p, _ in rows}
    if preview(data):
        # Append so the scope prefixes that select the masthead keep working.
        data = dict(data, scope=data["scope"].rstrip() + " " + PREVIEW.strip())
    if "historical" in modes:
        return dict(data, scope="Includes historical work with unverified independent review. " + data["scope"])
    if "demo" in modes and not data["scope"].casefold().startswith("fictional"):
        if data.get("review") == "external-pilot":
            return dict(data, scope="External pilot · Fictional demonstration. " + data["scope"])
        return dict(data, scope="Fictional demonstration. " + data["scope"])
    return data


def html(data, links, evidence, *, solo=False):
    """Inspect the markup without writing files. Use build() for verified linked exports."""
    rows = checked(data)
    pages = prepare(rows, links, evidence, pilot=data.get('review') == 'external-pilot', listed=joint(data))
    data, rows = view(data, rows, solo)
    data = labeled(data, rows, links, evidence)
    return document(data, rows, pages, {})


def exports(data, n_solo):
    """Pre-render only distinct options. The browser never needs the original ledger."""
    images, default, fallback = {}, None, None
    scopes = ["all", "solo"] if 0 < n_solo < len(data["papers"]) else ["all"]
    limits = ["all", "top"] if n_solo > 5 and data.get("review") != "external-pilot" else ["all"]
    for scope, limit, spacing in product(scopes, limits, ("compact", "roomy")):
        key = "-".join((scope, limit, spacing))
        try:
            image, alt = render(data, solo=scope == "solo",
                                recent=limit == "top", roomy=spacing == "roomy")
        except ImageTooTall:
            if limit == "top" or limits == ["all"]:
                raise
            continue
        buf = BytesIO()
        save_png(image, alt, buf)
        images[key] = dict(png=uri(buf.getvalue(), "image/png"))
        if key == "all-all-compact":
            default = (image, alt)
        elif key == "all-top-compact" and not default:
            fallback = (image, alt)
    return images, default or fallback


def build(data, links, out, ledger, *, solo=False):
    checked_root(out)
    need(out.is_dir(), "Use an existing private output directory")
    records = {}
    evidence = reviewed(ledger, records=records)
    rows = checked(data)
    pending = {}
    snapshots = {}
    for entry in links.values():
        if isinstance(entry.get("review"), dict):
            source = local_file(ledger.parent, entry["review"]["path"], ".html")
            if source not in snapshots:
                snapshots[source] = snapshot(source)
    pages = prepare(rows, links, evidence, records, out, pilot=data.get('review') == 'external-pilot',
                    ledger=ledger, pending=pending, metadata=data, listed=joint(data))
    data, rows = view(data, rows, solo)
    data = labeled(data, rows, links, evidence)
    for name in ("index.html", "scorecard.png"):
        if (out / name).exists() or (out / name).is_symlink():
            raise FileExistsError("Choose a fresh output location for the dashboard")
    images, default = exports(data, len(pages))
    doc = document(data, rows, pages, images)
    need(all(snapshot(path) == frozen for path, frozen in snapshots.items()),
         "Review changed during the build. Rebuild from the saved answers.")
    for target, report in pending.items():
        with target.open("x", encoding="utf-8") as f:
            f.write(report)
    save_card(*default, out / "scorecard.png")
    with (out / "index.html").open("x", encoding="utf-8") as f:
        f.write(doc)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("extract", type=Path)
    cli.add_argument("links", type=Path)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--solo", action="store_true", help="Omit coauthored research from every export")
    opt = cli.parse_args()
    build(read(regular_file(opt.extract)), read(regular_file(opt.links)), opt.folder,
          local_file(opt.links.parent, "claims.json", ".json"), solo=opt.solo)
