"""The small, reviewed scorecard extract shared by the PNG and the dashboard."""
from datetime import date
import re
from urllib.parse import unquote, urlsplit

from check_trace import need
from score_points import check_ids, portfolio, score

LABELS = ("Reproducibility", "Robustness", "Rigor", "Overall")
QUESTIONS = ("Can the original estimates be recovered?",
             "Is the result stable across analyses?",
             "Do the conclusions follow?")
TOOL_URL = "https://github.com/alexkustov/does-it-hold-up"
TOOL_LABEL = "Get the audit tool to see if your research holds up:"
MATERIALS_PREFIX = "Errata and updated replication materials for "
REPLICATION_RULE = ("A result is considered to be fully replicated if it's reproducible, robust, "
                    "and rigorous, scoring a B or better on each criterion.")
GRADE_KEY = (("A/A−", "Holds up"), ("B", "Some caveats"), ("C", "Major caveats"),
             ("D", "Partial support"), ("F", "Little support"))
LEGEND = {"full": "Fully replicated", "partial": "Partially replicated",
          "failed": "Not replicated", "open": "Open"}


def check(value, required, optional=()):
    need(isinstance(value, dict) and set(required) <= value.keys() <= set(required) | set(optional),
         "Unexpected or missing fields. Use a separate, reviewed extract.")


def clean(label):
    need(isinstance(label, str) and label.strip() and label.isprintable()
         and not re.search(r"[/\\@]|(?:file|https?):", label, re.I),
         "Use single-line labels without addresses or paths.")
    check_public_text(label)
    return label.strip()


_LOCAL_SUFFIXES = (
    "localhost", "local", "localdomain", "lan", "home", "internal", "intranet",
    "private", "corp", "arpa", "onion", "test", "invalid", "example",
    "localtest.me", "lvh.me", "nip.io", "sslip.io",
)
_TOKEN = re.compile(
    r"(?<![a-z0-9])(?:"
    r"(?:github_pat_|gh[pousr]_|sk_(?:live|test)_|sk-(?:proj|svcacct)-|xox[baprs]-)[a-z0-9_-]{8,}|"
    r"sk-[a-z0-9]{20,}|(?-i:(?:AKIA|ASIA)[A-Z0-9]{16}|AIza[\w-]{30,})|"
    r"eyJ[a-z0-9_-]+\.[a-z0-9_-]+\.[a-z0-9_-]+|"
    r"(?:access[-_ ]?token|private[-_ ]?token|api[-_ ]?key|token|password|x-amz-signature)\s*=\s*\S+|"
    r"bearer\s+[a-z0-9._~-]{12,})", re.IGNORECASE,
)
_SECRET_PATH = re.compile(
    r"(?<![a-z0-9])(?:"
    r"(?:key|signed)(?=[/;:,\s])|"
    r"(?:(?:api|access|private)[-_]?key|(?:access|refresh|auth|private|download|security)?[-_]?token|"
    r"secret|password|passwd|auth|authorization|bearer|session(?:id)?|jsessionid|"
    r"credentials?|signature|sig|jwt|view[-_]?only|x[-_](?:amz|goog)[-_]\w+)"
    r"(?=[/;:,\s_-]))",
    re.IGNORECASE,
)


def check_public_text(value):
    need(not _TOKEN.search(value), "Remove private credentials from the scorecard before exporting.")


def _public_materials_url(url):
    """Inspect the original address offline. Only the author can verify public access."""
    if (not isinstance(url, str) or not url.startswith("https://") or not url.isprintable()
            or re.search(r"""[\\\s<>"'?#]|%(?![0-9a-fA-F]{2})""", url)):
        return False
    try:
        parts = urlsplit(url)
        # Require a DNS name. This also excludes numeric, shortened and IPv6 IP literals.
        host, colon, port = parts.netloc.partition(":")
        if colon and not (re.fullmatch(r"[0-9]{1,5}", port) and 1 <= int(port) <= 65535):
            return False
        host = host.encode("idna").decode("ascii").lower()
        labels = host.split(".")
        if (_TOKEN.search(host) or len(host) > 253 or len(labels) < 2
                or not re.fullmatch(r"[a-z]{2,}|xn--[a-z0-9-]+", labels[-1])
                or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", s) for s in labels)
                or any(host == s or host.endswith("." + s) for s in _LOCAL_SUFFIXES)):
            return False
        # Inspect nested escapes without rewriting the link printed in either format.
        path = parts.path
        for _ in range(4):
            if not re.search(r"%[0-9a-fA-F]{2}", path):
                return (path.isprintable() and not re.search(r'[\\<>"?#=]|://|:[^/:@]*@', path)
                        and not _SECRET_PATH.search(path) and not _TOKEN.search(path))
            path = unquote(path, errors="strict")
    except ValueError:
        # URL, IDNA and UTF-8 parser errors can contain a private address.
        return False
    return False


def materials(data):
    """Use the author's approved link and spelling. Never infer a site or surname."""
    if "materials_url" not in data:
        return None
    url = data["materials_url"]
    need(_public_materials_url(url),
         "Use a stable public HTTPS materials link without credentials, tokens, queries or fragments.")
    need(isinstance(data.get("author"), str) and data["author"].strip(),
         "Supply the author name with the materials link.")
    return clean(data.get("materials_name", data["author"])), url


def orcid_url(data):
    """Validate the optional author identifier locally and use only the ORCID host."""
    if "orcid" not in data:
        return None
    need(isinstance(data.get("author"), str) and data["author"].strip(),
         "Supply an author name when including an ORCID.")
    value = data["orcid"]
    need(isinstance(value, str), "Supply the ORCID as text.")
    identifier = value.removeprefix("https://orcid.org/")
    need(re.fullmatch(r"(?:[0-9]{4}-){3}[0-9]{3}[0-9X]", identifier),
         "Use a hyphenated ORCID or its https://orcid.org/ URL.")
    # ISO 7064 MOD 11-2. The last character is X when the check value is ten.
    total = 0
    for digit in identifier.replace("-", "")[:-1]:
        total = (total + int(digit)) * 2
    need(identifier[-1] == "0123456789X"[(1 - total) % 11], "Invalid ORCID check digit.")
    return "https://orcid.org/" + identifier


def masthead(data):
    kind = "A good-faith AI self-audit"
    scope = data["scope"].casefold()
    if data.get("review") == "external-pilot":
        kind = "External pilot of selected results"
    elif scope.startswith("includes historical work with unverified independent review."):
        kind = "Audit including earlier work · Review unverified"
    elif scope.startswith("fictional"):
        kind = "Fictional example"
    elif scope.startswith("external"):
        kind = "External AI-assisted review"
    if preview(data):
        kind = "Private preview · " + kind
    return kind + (" for " + data["author"] if data.get("author") else "")


def groups(rows, *, solo=False):
    """Partition the verified papers before any limit on which titles appear."""
    individual = [row for row in rows if row[0]["authorship"] == "solo"]
    if solo:
        need(individual, "No solo papers available for this view.")
        return individual, []
    return individual, [row for row in rows if row[0]["authorship"] == "coauthored"]


def paper_rows(data, rows, *, solo=False):
    """Only an explicitly external pilot can display selected joint studies."""
    if data.get("review") == "external-pilot":
        need(not solo, "A selected external pilot has no solo-author view.")
        return rows, []
    if joint(data) and not solo:
        # The author chose to list joint work. Every paper has a title and a report.
        return rows, []
    return groups(rows, solo=solo)


def _display_group(rows, label):
    """Show outcomes by status, without exposing which joint paper earned each dot."""
    scores = portfolio(rows)
    n = scores["fully_replicated"]
    marks = [k for k in LEGEND for _ in range(n[k])]
    alt = ", ".join(f"{n[k]} {text.lower()}" for k, text in LEGEND.items() if n[k])
    unit = "solo paper" if label == "Solo-authored" else "paper"
    papers = f"{len(rows)} {unit}" + ("s" if len(rows) != 1 else "")
    claim = "selected claim" if label == "Selected claims" else "claim"
    if n["main"] == 1:
        title = f"1 {claim} in {papers} · {LEGEND[marks[0]]}"
    else:
        prep = "across" if len(rows) > 1 else "in"
        title = f"{n['full']} of {n['main']} {claim}s fully replicated {prep} {papers}"
        if n["open"]:
            title += f" · {n['open']} open"
    return dict(label=label, scores=scores, marks=marks, headline=title, alt=alt)


def scorecard_groups(data, rows, *, solo=False):
    """Summarize the active scope before limiting the list of individual titles."""
    if tracked(data, rows) and not solo:
        return track_groups(data, rows)
    visible, joint = paper_rows(data, rows, solo=solo)
    summaries = [_display_group(rows, "All papers")] if joint else []
    if visible:
        label = "Selected claims" if data.get("review") == "external-pilot" else "Solo-authored"
        summaries.append(_display_group(visible, label))
    return visible, summaries


def checked(data):
    check(data, ("scope", "version", "date", "papers"),
          ("author", "orcid", "review", "materials_name", "materials_url", "joint_display", "theme"))
    need(data.get("theme", THEME) == THEME, "Unknown theme. Omit the field for the original look.")
    if "joint_display" in data:
        need(data["joint_display"] == "all" and "review" not in data,
             "Use joint_display \"all\" only for the author's own self-audit.")
    if "review" in data:
        need(data["review"] == "external-pilot" and isinstance(data["scope"], str)
             and data["scope"].casefold().startswith("external"),
             "An external pilot requires an explicit external scope.")
    orcid_url(data)
    materials(data)
    date.fromisoformat(data["date"])
    for k in ("scope", "version", "author", "materials_name"):
        if k in data:
            clean(data[k])
    need(isinstance(data["papers"], list) and data["papers"], "No papers supplied.")
    rows = []
    for i, p in enumerate(data["papers"]):
        check(p, ("name", "year", "claims"),
              ("flag", "finding", "authorship", "abbrev", *FORK_PAPER_FIELDS))
        for k in ("name", "abbrev", "flag", "finding"):
            if k in p:
                clean(p[k])
        check_fork_fields(data, p)
        need(isinstance(p["year"], str) and re.fullmatch(r"\d{4}[a-z]?", p["year"]),
             "Use a four-digit year with an optional lowercase suffix.")
        need(p.get("authorship") in ("solo", "coauthored"),
             "Identify each paper as solo or coauthored before displaying any titles.")
        need(isinstance(p["claims"], list), "Supply a list of main results.")
        for c in p["claims"]:
            check(c, ("code", "points", "main"), ("marks",))
            need(c["main"] is True, "Supply all main results only.")
        rows.append((p, score(dict(p, id=str(i)))))
    check_ids([{"id": p["year"] + " " + p["name"]} for p, _ in rows], "id")
    need(not any(track(p) == "qualitative" for p, _ in rows) or joint(data)
         or all(p["authorship"] == "solo" for p, _ in rows),
         "List every paper before adding a qualitative track. A hidden aggregate would mix the two methods.")
    return sorted(rows, key=lambda item: item[0]["year"], reverse=True)


# ---------------------------------------------------------------------------
# Fork additions (scdenney/does-it-hold-up). Everything below is inactive unless
# the extract sets joint_display or gives a paper a qualitative track.
# ---------------------------------------------------------------------------

TRACKS = ("quantitative", "qualitative")
THEME = "pixels-and-patterns"
FORK_URL = "https://github.com/scdenney/does-it-hold-up"
FORK_LABEL = "This version lists joint work and adds a qualitative track:"
FORK_PAPER_FIELDS = ("track", "coauthors", "joint_notice_date")
QUAL_LABELS = ("Traceability", "Corroboration", "Rigor", "Overall")
QUAL_QUESTIONS = ("Can the cited evidence be recovered?",
                  "Does the claim hold against other sources?",
                  "Do the conclusions follow?")
QUAL_RULE = ("A qualitative claim is considered to be fully supported if it's traceable, "
             "corroborated, and rigorous, scoring a B or better on each criterion.")
QUAL_LEGEND = {"full": "Fully supported", "partial": "Partially supported",
               "failed": "Not supported", "open": "Open"}
QUAL_NOTE = ("The qualitative track extends the original method. It checks sources "
             "in place of data and counts separately from the replication headline.")
PREVIEW = "Private preview. Coauthors have not yet been informed. "
JOINT_NOTICE = ("Grades are the auditing author's own assessment of joint work. "
                "No coauthor has endorsed them.")


def joint(data):
    """The author's explicit choice to list coauthored papers with their grades."""
    return data.get("joint_display") == "all"


def track(paper):
    return paper.get("track", "quantitative")


def labels_for(paper):
    """Column names, questions, rule and dot legend for one paper's track."""
    if track(paper) == "qualitative":
        return QUAL_LABELS, QUAL_QUESTIONS, QUAL_RULE, QUAL_LEGEND
    return LABELS, QUESTIONS, REPLICATION_RULE, LEGEND


def check_fork_fields(data, p):
    if "track" in p:
        need(p["track"] in TRACKS, "Use track \"quantitative\" or \"qualitative\".")
    for k in ("coauthors", "joint_notice_date"):
        if k in p:
            need(joint(data) and p.get("authorship") == "coauthored",
                 "Name coauthors only for coauthored papers under joint_display.")
    if "coauthors" in p:
        clean(p["coauthors"])
    if "joint_notice_date" in p:
        need(isinstance(p["joint_notice_date"], str), "Use an ISO date for joint_notice_date.")
        date.fromisoformat(p["joint_notice_date"])


def preview(data):
    """A joint display stays a private preview until every coauthored paper has a notice date."""
    return joint(data) and any(p.get("authorship") == "coauthored" and "joint_notice_date" not in p
                               for p in data["papers"])


def forked(data):
    """Credit the fork wherever one of its additions shapes the output."""
    return (joint(data) or "theme" in data
            or any(track(p) == "qualitative" for p in data["papers"]))


def tracked(data, rows):
    """Use the track layout when joint work is listed or any paper is qualitative."""
    return joint(data) or any(track(p) == "qualitative" for p, _ in rows)


def track_groups(data, rows):
    """One listed group per track. The first group supplies the headline."""
    summaries = []
    present = [t for t in TRACKS if any(track(p) == t for p, _ in rows)]
    for t in present:
        members = [row for row in rows if track(row[0]) == t]
        label = t.capitalize() if len(present) > 1 or t == "qualitative" else "All papers"
        summary = _display_group(members, label)
        if t == "qualitative":
            n = summary["scores"]["fully_replicated"]
            summary["headline"] = summary["headline"].replace("fully replicated", "fully supported")
            for k, text in QUAL_LEGEND.items():
                summary["headline"] = summary["headline"].replace("· " + LEGEND[k], "· " + text)
            summary["alt"] = ", ".join(f"{n[k]} {text.lower()}" for k, text in QUAL_LEGEND.items() if n[k])
        summaries.append(dict(summary, kind="list", track=t, papers=members))
    return rows, summaries
