"""Render the reviewed, local paper pages and scorecard from the same records."""
import base64
import csv
from hashlib import sha256
from html import escape as h
from io import StringIO
from pathlib import Path
import re
from urllib.parse import quote

from card_data import (FORK_LABEL, FORK_URL, GRADE_KEY, JOINT_NOTICE, LABELS, LEGEND as STATUS,
                       MATERIALS_PREFIX, QUAL_NOTE, QUESTIONS, REPLICATION_RULE, TOOL_LABEL, TOOL_URL,
                       check, forked, joint, labels_for, masthead, materials, scorecard_groups,
                       track, tracked)
from check_trace import need, text
from native_package import package_folder
from score_points import DIMENSIONS, grade, outcome, result_grade

ASSETS = Path(__file__).resolve().parents[1] / "assets"
KEYS = (*DIMENSIONS, "overall")
STYLE = {"full": "full", "partial": "part", "failed": "fail", "open": "open"}
COLUMNS = "".join(f"<span>{label}</span>" for label in LABELS)


def handoff_links(entry):
    folder = package_folder(entry.get("package_kind", "updated"))
    return {folder + "/README.md": folder, "Errata.pdf": "Errata PDF"}


def uri(data, mime):
    return "data:" + mime + ";base64," + base64.b64encode(data).decode("ascii")


def anchor(key):
    return "paper-" + sha256(key.encode()).hexdigest()[:16]


def external(url, label):
    return f'<a href="{h(url)}" rel="noopener noreferrer" target="_blank">{h(label)} ↗</a>'


def brand():
    return f"""<a class="toolHome" href="{h(TOOL_URL)}" rel="noopener noreferrer" target="_blank"><strong><img src="{uri((ASSETS / 'venn.png').read_bytes(), 'image/png')}" class="venn" width="37" height="35" alt="">Does It Hold Up?</strong></a>"""


def header(data):
    from card_data import orcid_url

    label = masthead(data)
    link = orcid_url(data)
    if data.get("author"):
        name = "<b>" + h(data["author"]) + "</b>"
        if link:
            name = f'<a class="authorLink" href="{h(link)}" rel="noopener noreferrer" target="_blank">{name}</a>'
        label = h(label[:-len(data["author"])]) + name
    return f"""<header>{brand()}
    <span>{label}</span></header>"""


def materials_link(data):
    source = materials(data)
    if not source:
        return ""
    name, url = source
    return (f'<a class="auditRepo" href="{h(url)}" rel="noopener noreferrer" target="_blank">'
            f'<span class="materialsLabel">{MATERIALS_PREFIX}<strong>{h(name)}</strong>:</span>'
            f'<span class="materialsAddress">{h(url[8:])} ↗</span></a>')


def footer(target, label, *, pilot=False, link="", fork=False):
    credit = f"{FORK_LABEL}\n    {external(FORK_URL, FORK_URL[8:])}<br>" if fork else ""
    notice = "<div>External pilot · No author review</div>" if pilot else ""
    if target:
        link = f'<a href="#{target}">{h(label)}</a>'
    logo = uri((ASSETS / "pbd.png").read_bytes(), "image/png")
    return f"""<footer><div>{link}{notice}<div>{credit}{TOOL_LABEL}
    {external(TOOL_URL, TOOL_URL[8:])}</div></div>
    <img class="brand" src="{logo}" alt="Popular by Design"></footer>"""


def questions(labels=LABELS, asked=QUESTIONS):
    fields = '<i aria-hidden="true"></i>'.join(
        f"<span><strong>{k}</strong> {q}</span>" for k, q in zip(labels, asked))
    return f'<div class="qWrap" role="region" aria-label="The three checks" tabindex="0"><div class="threeQ">{fields}</div></div>'


def guide(paper, pending):
    return '<p class="methodLink"><a href="#method">How the grades work</a></p>'


def grade_key():
    return '<div class="gradeKey">' + "".join(
        f'<span><b>{letter}</b> {text}</span>' for letter, text in GRADE_KEY) + '</div>'


def legend(pending, names=STATUS):
    marks = "".join(f'<span class="status {STYLE[k]}">{v}</span>' for k, v in names.items()
                    if pending or k != "open")
    return f'<div class="legend"><div><b>One dot per main result</b>{marks}</div>{grade_key()}</div>'


def letters(values, labels=LABELS):
    return "".join(f'<span><small>{label}</small><b class="grade{v}">{v}</b></span>'
                   for label, v in zip(labels, values, strict=True))


def grades(summary, labels=LABELS):
    return ''.join(f'<span class="avg"><small>{label}</small><b class="grade{summary[key]["grade"]}">{summary[key]["grade"]}</b></span>'
                   for key,label in zip(KEYS, labels, strict=True))


def dots(page):
    items = []
    names = labels_for(page["paper"])[3]
    for claim in page["items"]:
        status = outcome(claim["points"])
        label = h(claim["name"] + " · " + names[status])
        items.append(f'<a class="dot {STYLE[status]}" href="#{claim["target"]}" title="{label}" aria-label="{label}"></a>')
    return '<span class="dots single">' + "".join(items) + "</span>"


def row(lead, summary, css, labels=LABELS):
    return f'<div class="chartRow {css}">{lead}<div class="quad">{grades(summary, labels)}</div></div>'


def tally(summary):
    beads = "".join(f'<i class="bead {status}"></i>' for status in summary["marks"])
    description = h(summary["alt"])
    return f'<span class="tally" role="img" aria-label="{description}" title="{description}">{beads}</span>'


def group(summary, *, expandable=False, ids=("soloHeading", "soloList"), labels=LABELS):
    css = "aggregate" if summary["label"] == "All papers" and summary.get("kind") != "list" else "band solo"
    label = f'<strong>{h(summary["label"])}</strong>'
    if expandable:
        label = f"""<div class="soloLabel"><button type="button" class="soloToggle" id="{ids[0]}"
        aria-controls="{ids[1]}" aria-expanded="true">{label}
        <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true">
        <path d="M2.5 5.5L8 11l5.5-5.5" fill="none" stroke="currentColor" stroke-width="2"
        stroke-linecap="round" stroke-linejoin="round"/></svg></button>
        <span class="recentHint"></span></div>"""
    lead = f'<div class="groupName">{label}{tally(summary)}</div>'
    return row(lead, summary["scores"], "groupRow " + css, labels)


def headlines(summaries):
    headings = [f'<h1 class="replicationHeadline">{h(s["headline"])}</h1>' for s in summaries]
    if len(headings) == 1:
        return headings[0]
    return f'<div class="aggregate">{headings[0]}</div><div class="soloKey">{headings[1]}</div>'


def paper_row(page, i):
    p = page["paper"]
    journal = h(page["entry"].get("journal", ""))
    lead = f"""<div class="paperName"><span class="journal">
    <small title="{journal}">{h(p.get("abbrev", ""))}</small><span class="paperYear">{h(p["year"])}</span></span>
    <div><a class="paperLink" href="#{page["id"]}">{h(p["name"])}</a><span class="paperMeta">{dots(page)}{coauthors(p)}</span></div></div>"""
    return row(lead, page["summary"], "paperRow" + (" older" if i >= 5 else ""), labels_for(p)[0])


def controls(n, mixed, *, pilot=False, titles="Solo titles"):
    options = []
    if mixed:
        options.append(("Papers", "scope", [("all", "All papers"), ("solo", "Solo only")]))
    if n > 5 and not pilot:
        options.append((titles, "limit", [("all", "All"), ("top", "Most recent")]))
    options.append(("Spacing", "spacing", [("compact", "Compact"), ("roomy", "Roomy")]))
    fields = []
    for head, key, choices in options:
        buttons = "".join(f'<button type="button" data-{key}="{v}" aria-pressed="{str(j == 0).lower()}">{label}</button>'
                          for j, (v, label) in enumerate(choices))
        kind = ' class="scopeSwitch"' if key == 'scope' else ''
        fields.append(f'<fieldset{kind}><legend>{head}</legend><div class="choices">{buttons}</div></fieldset>')

    def icon(path):
        return ('<svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" '
                'fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" '
                'stroke-linecap="round">' + path + '</svg>')

    png = icon('<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m4 18 5-5 3 3 4-5 5 6"/>')
    html = icon('<rect x="2" y="4" width="20" height="16" rx="2"/><path d="M2 9h20M6 6.5h.2M9 6.5h.2"/>')
    print_icon = icon('<path d="M6 9V3h12v6M6 17H3V9h18v8h-3M6 14h12v7H6zM17 11.5h.8"/>')
    return f"""<aside class="settings" aria-label="Scorecard options">
    <details class="disclosure" open><summary>Display and downloads</summary>
    <div class="panel"><h2>Display</h2>{"".join(fields)}
    <h2 class="downloadHeading">Downloads</h2>
    <div class="output"><a href="scorecard.png" download id="png">{png}PNG image</a>
    <button type="button" id="save">{html}Interactive HTML</button>
    <button type="button" id="print">{print_icon}Print / PDF</button>
    <span id="size" hidden>Use the most recent titles for a shorter PNG.</span></div></div>
    </details></aside>"""


def scorecard(data, rows, pages):
    if tracked(data, rows):
        return tracked_scorecard(data, rows, pages)
    pilot = data.get("review") == "external-pilot"
    _, summaries = scorecard_groups(data, rows)
    pending = bool(summaries[0]["scores"]["fully_replicated"]["open"])
    key = legend(pending)
    if pending and len(summaries) == 2 and not summaries[1]["scores"]["fully_replicated"]["open"]:
        key = f'<div class="aggregate">{key}</div><div class="soloKey">{legend(False)}</div>'
    averages = "".join(group(s, expandable=bool(pages) and s["label"] == "Solo-authored")
                       for s in summaries)
    details = ""
    hint = "The small dots summarize all claims in each group."
    if pages:
        hint += " The dots under a paper title open the evidence for individual claims."
        papers = "".join(paper_row(page, i) for i, page in enumerate(pages))
        if pilot:
            details = '<div class="sectionHead"><h2>Selected papers</h2></div>' + papers
        else:
            details = f'<div id="soloList" role="group" aria-labelledby="soloHeading">{papers}</div>'
    return f"""<section id="scorecard" class="view">
    {headlines(summaries)}
    <div class="keyBlock" data-zone="top">{questions()}<p class="replicationRule">{REPLICATION_RULE}</p></div>
    <section class="chart"><div class="chartRow chartHead"><h2>Average grades</h2>
    <div class="quad">{COLUMNS}</div></div>
    {averages}{details}</section>
    <div class="keyBlock" data-zone="bottom">{key}</div>
    <details class="scope"><summary>What the audit covered</summary>
    <p>Each paper has equal weight. {hint} {h(data["scope"])}</p>
    </details><p class="methodLink"><a href="#method">How the grades work</a></p>
    {footer("", "", pilot=pilot, link=materials_link(data), fork=forked(data))}</section>"""


def estimate_table(table, target):
    check(table, ("caption", "columns", "rows"), ("note",))
    need("note" not in table or text(table["note"]), "Explain the units and uncertainty.")
    columns, rows = table["columns"], table["rows"]
    need(text(table["caption"]) and isinstance(columns, list) and columns
         and all(map(text, columns)) and isinstance(rows, list) and rows, "Supply labeled estimates.")
    buf = StringIO(newline="")
    writer = csv.writer(buf)
    markup = []
    for i, row in enumerate([columns, *rows]):
        need(isinstance(row, list) and len(row) == len(columns)
             and all(type(x) in (str, int, float) for x in row), "Check estimate table cells.")
        def cell(value):
            s = str(value)
            # Export reviewed text as text, including spreadsheet formula prefixes.
            if s.lstrip().startswith(("=", "+", "-", "@")) and not re.fullmatch(r"[+-]?\d+(\.\d+)?", s):
                return "'" + s
            return s
        writer.writerow([cell(x) for x in row])
        tag = "th" if i == 0 else "td"
        markup.append("<tr>" + "".join(f"<{tag}>{h(str(x))}</{tag}>" for x in row) + "</tr>")
    data = uri(buf.getvalue().encode("utf-8-sig"), "text/csv")
    return f"""<details class="estimates"><summary>Estimates and uncertainty</summary><div class="data">
    <table><caption>{h(table['caption'])}</caption><thead>{markup[0]}</thead><tbody>{"".join(markup[1:])}</tbody></table></div>
    <p class="small">{h(table.get("note",""))}</p><a download="{target}.csv" href="{data}">Download estimates (CSV)</a></details>"""


def result(item, link, flags, labels=LABELS, names=STATUS):
    pts, key = item["points"], item["target"]
    status = outcome(pts)
    values = [grade(x) for x in pts] + [result_grade(pts)]
    proof = "".join(f'<div><dt>{label} <b>{grade(v)}</b></dt><dd>{h(reason)}</dd></div>'
                    for label, v, reason in zip(labels, pts, item["reasons"]))
    info = f'<span class="finding">{h(item["description"])}</span>' if item.get("description") else ""
    extra = ""
    if item.get("quote"):
        extra += ('<details class="excerpt"><summary>Original wording</summary><blockquote>'
                  + h(item["quote"]) + '</blockquote></details>')
    if "estimates" in item:
        extra += estimate_table(item["estimates"], key)
    return f"""<section class="item" id="{key}"><details class="result">
    <summary><span class="openicon" aria-hidden="true"></span>
    <span class="copy"><span class="line"><strong>{h(item["name"])}</strong>
    <span class="status {STYLE[status]}">{names[status]}</span></span>{info}</span>
    <span class="letters">{letters(values, labels)}</span></summary>
    <div class="proof"><dl>{proof}</dl>
    <div class="sources"><span>{h(item.get('location', ''))}</span><span><a href="{link}">Evidence report</a>
    <a href="#{key}">Link to result</a></span></div>{extra}</div></details>{flags}</section>"""


def issues(page):
    """Link each affected result to the verified, grouped correction or unresolved check."""
    record = page["record"]
    flags = {item["code"]: [] for item in page["items"]}
    blocks = []
    groups = {}
    for row in record.get("occurrences", []):
        kind = row["status"]
        if kind == "correction":
            groups.setdefault((kind, row["issue"] or row["id"]), []).append(row)
    for i, ((kind, _), rows) in enumerate(groups.items()):
        key = f'{page["id"]}-issue-{i+1}'
        label = "Correction"
        title = h(rows[0]["location"])
        for code in {code for r in rows for code in r["claims"]}:
            flags[code].append(f'<a class="flag" href="#{key}">{label} · {title} ↓</a>')
        body = []
        for row in rows:
            line = f'<p>{h(row["why"])}</p>'
            if len(rows) > 1:
                line = f'<p class="loc">{h(row["location"])}</p>' + line
            if kind == "correction":
                line += f"""<div class="diff"><span>Published <b>{h(row['printed'])}</b></span>→
                <span>Corrected <b>{h(row['maintained'])}</b></span></div>
                <p>{h(row['belief'])}</p><p>{h(row['reuse'])}</p>"""
            body.append(line)
        blocks.append(f'<div class="repair" id="{key}" tabindex="-1"><h3>{label} · {title}</h3>{"".join(body)}</div>')
    auto = {code: len(links) for code, links in flags.items()}
    for note in page["entry"].get("notes", []):
        check(note, ("title", "body", "location", "codes"), ("more",))
        codes = note["codes"]
        need(isinstance(codes, list) and all(text(v) for k, v in note.items() if k != "codes")
             and all(text(code) and code in flags for code in codes) and len(set(codes)) == len(codes),
             "Link each note to the affected main results.")
        key = f'{page["id"]}-issue-{len(blocks)+1}'
        title = h(note["title"])
        for code in codes:
            flags[code].append(f'<a class="flag" href="#{key}">{title} ↓</a>')
        more = ('<details><summary>Details</summary><p>' + h(note["more"]) + '</p></details>'
                if note.get("more") else "")
        blocks.append(f'<div class="repair" id="{key}" tabindex="-1"><h3>{title}</h3>'
                      f'<p class="loc">{h(note["location"])}</p><p>{h(note["body"])}</p>{more}</div>')
    for code, links in flags.items():
        if len(links) > 1:
            n, m = auto[code], len(links) - auto[code]
            labels = [f"{n} correction{'s' if n > 1 else ''}"] if n else []
            if m:
                labels.append(f"{m} note{'s' if m > 1 else ''}")
            flags[code] = ['<details class="related"><summary>' + " · ".join(labels)
                           + '</summary>' + "".join(links) + '</details>']
    if not blocks:
        return flags, ""
    return flags, ('<section class="repairs"><h2>Corrections and open questions</h2>'
                   + "".join(blocks) + "</section>")


def paper_page(page, pages, data):
    p, entry, s = page["paper"], page["entry"], page["summary"]
    c = s["fully_replicated"]
    target, link = page["id"], h(quote(entry["report"]))
    select, directory = "", ""
    if len(pages) > 1:
        options = "".join(f'<option value="{q["id"]}"{" selected" if q is page else ""}>'
                          f'{h(q["paper"]["year"] + " · " + q["paper"]["name"])}</option>' for q in pages)
        select = f'<select aria-label="Switch paper">{options}</select>'
        directory = "papers"
    pilot = data.get("review") == "external-pilot"
    headline = entry.get("lead", "")
    title = entry.get("title", p["name"])
    source = ""
    if entry.get("doi"):
        doi = entry["doi"]
        need(re.fullmatch(r"10\.\d{4,9}/[^\s?#]+", doi), "Use a DOI without an address prefix.")
        source = external("https://doi.org/" + quote(doi, safe="/();:.-_"), "Published paper")
    publication = " · ".join(h(v) for v in (entry.get("authors"), entry.get("journal", p.get("abbrev")), p["year"]) if v)
    labels, asked, _, names = labels_for(p)
    columns = "".join(f"<span>{label}</span>" for label in labels)
    intro = entry.get("intro", p.get("finding") or p.get("flag", ""))
    lead = f'<div><h2>Research questions</h2><p>{h(headline)}</p></div>' if headline and headline != title else ""
    if intro and intro != headline:
        lead += f'<div><h2>Main findings</h2><p>{h(intro)}</p></div>'
    if lead:
        lead = f'<section class="profileIntro">{lead}</section>'
    setting = f'<p class="setting">{h(entry["setting"])}</p>' if entry.get("setting") else ""
    flags, repairs = issues(page)
    results = "".join(result(item, link, "".join(flags[item["code"]]), labels, names) for item in page["items"])
    expand = '<button type="button" class="expand">Expand all</button>' if len(page["items"]) > 1 else ""
    evidence = f'<a href="{link}">Full evidence report</a>'
    if entry.get("handoff"):
        for path, label in handoff_links(entry).items():
            if track(p) == "qualitative" and not path.endswith(".pdf"):
                label = "Source appendix"
            evidence += f' <a href="{h(quote(entry["handoff"] + "/" + path))}">{label}</a>'
    if entry.get("package"):
        evidence += f' <a href="{h(quote(entry["package"]))}">Replication package</a>'
    note = "".join(f"<p>{h(p[k])}</p>" for k in ("flag", "finding")
                   if p.get(k) and p[k] != intro and p[k] != entry.get("setting"))
    count = "Selected claims" if pilot else "Paper average"
    heading = ("Selected result" if pilot else "Main result") + ("s" if len(page["items"]) > 1 else "")
    return f"""<article id="{target}" class="view" data-name="{h(p['name'])}" hidden>
    <nav><a href="#scorecard">← Scorecard</a>{select}</nav>
    <h1 class="paperTitle">{h(title)}</h1>
    <div class="publication"><span>{publication}</span>{source}</div>{joint_note(p, data)}{lead}{setting}
    <div class="listTop"><div><h2>{heading}</h2>{expand}</div><div class="heads" aria-hidden="true">{columns}</div></div>
    <div class="stats band"><span class="count">{count}</span>
    <div class="letters" aria-label="{count}">{grades(s, labels)}</div></div>
    {results}{questions(labels, asked)}{track_note(p)}{guide(True, c["open"])}{repairs}
    <details class="scope"><summary>What the audit covered</summary>
    <p>{h(entry.get("scope", data["scope"]))} · Protocol version · {h(data['version'])}</p><p>{h(entry['roles'])}</p>
    {note}</details>
    <div class="tools">{evidence}</div>
    {footer(directory, "Selected papers →" if pilot else list_title(data) + " →", pilot=pilot, fork=forked(data))}</article>"""


def catalogue(pages, *, pilot=False, title="All solo papers", fork=False):
    rows = []
    for page in pages:
        p, e, key = page["paper"], page["entry"], page["id"]
        c = page["summary"]["fully_replicated"]
        desc = e.get("intro") or p.get("finding") or p.get("flag") or ""
        issues_link = ""
        if e.get("notes") or page["record"].get("issues"):
            issues_link = f'<a href="#{key}-issue-1">Corrections and open questions</a>'
        rows.append(f"""<li><div><a class="paperLink" href="#{key}">{h(p['name'])}</a>
        <span>{p["year"]} {h(p.get("abbrev",""))}</span></div><p>{h(desc)}</p>
        <div class="tools">{issues_link}
        <a href="{h(quote(e['report']))}">Full evidence report</a></div></li>""")
    return f"""<section id="papers" class="view" hidden><nav><a href="#scorecard">← Scorecard</a></nav>
    <h1>{"Selected papers" if pilot else title}</h1><ol>{"".join(rows)}</ol>{footer("", "", pilot=pilot, fork=fork)}</section>"""


# ---------------------------------------------------------------------------
# Fork additions (scdenney/does-it-hold-up): listed joint work and tracks.
# ---------------------------------------------------------------------------

def list_title(data):
    return "All papers" if joint(data) else "All solo papers"


def coauthors(paper):
    """The author's reviewed short form, such as "with Ward and Green"."""
    return f'<span class="coauthors">{h(paper["coauthors"])}</span>' if paper.get("coauthors") else ""


def track_note(paper):
    return f'<p class="small trackNote">{h(QUAL_NOTE)}</p>' if track(paper) == "qualitative" else ""


def joint_note(paper, data):
    """Say whose assessment this is, and whether coauthors know about it."""
    if not joint(data) or paper.get("authorship") != "coauthored":
        return ""
    told = ("Coauthors were informed on " + paper["joint_notice_date"] + "."
            if "joint_notice_date" in paper else "Coauthors have not yet been informed.")
    return f'<p class="small jointNote">{h(JOINT_NOTICE)} {h(told)}</p>'


def joint_line(data):
    """Keep the statement about joint work in view on the scorecard, outside the folded scope."""
    if not joint(data) or all(p["authorship"] == "solo" for p in data["papers"]):
        return ""
    return f'<p class="small jointNote">{h(JOINT_NOTICE)}</p>'


def tracked_scorecard(data, rows, pages):
    """One listed group per track. The first group supplies the headline and the top questions."""
    _, summaries = scorecard_groups(data, rows)
    pending = any(s["scores"]["fully_replicated"]["open"] for s in summaries)
    first = summaries[0]["papers"][0][0]
    labels, asked, rule, names = labels_for(first)
    hint = "The small dots summarize all claims in each group."
    if pages:
        hint += " The dots under a paper title open the evidence for individual claims."
    blocks = ""
    for n, s in enumerate(summaries):
        sample = s["papers"][0][0]
        own, own_asked, own_rule, _ = labels_for(sample)
        if n:
            # A later track brings its own column names, questions and rule.
            heads = "".join(f"<span>{label}</span>" for label in own)
            blocks += (f'<div class="chartRow chartHead trackHead"><h2>{h(s["label"])} track</h2>'
                       f'<div class="quad">{heads}</div></div>'
                       f'<div class="trackIntro"><p class="trackHeadline">{h(s["headline"])}</p>'
                       f'{questions(own, own_asked)}<p class="replicationRule">{h(own_rule)}</p>'
                       f'{track_note(sample)}</div>')
        members = [page for page in pages if track(page["paper"]) == s["track"]]
        ids = ("trackHeading-" + s["track"], "trackList-" + s["track"])
        blocks += group(s, expandable=bool(members), ids=ids, labels=own)
        if members:
            listed = "".join(paper_row(page, i) for i, page in enumerate(members))
            blocks += (f'<div id="{ids[1]}" class="paperList" role="group" '
                       f'aria-labelledby="{ids[0]}">{listed}</div>')
    opening = track_note(first)
    return f"""<section id="scorecard" class="view">
    <h1 class="replicationHeadline">{h(summaries[0]["headline"])}</h1>
    <div class="keyBlock" data-zone="top">{questions(labels, asked)}<p class="replicationRule">{h(rule)}</p>{opening}</div>
    <section class="chart"><div class="chartRow chartHead"><h2>Average grades</h2>
    <div class="quad">{"".join(f"<span>{label}</span>" for label in labels)}</div></div>
    {blocks}</section>
    <div class="keyBlock" data-zone="bottom">{legend(pending, names)}</div>{joint_line(data)}
    <details class="scope"><summary>What the audit covered</summary>
    <p>Each paper has equal weight. {hint} {h(data["scope"])}</p>
    </details><p class="methodLink"><a href="#method">How the grades work</a></p>
    {footer("", "", link=materials_link(data), fork=True)}</section>"""
