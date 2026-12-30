"""Draw a local, accessible PNG from the same reviewed extract as the dashboard."""
import argparse
from contextlib import contextmanager
from functools import lru_cache
from math import ceil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from PIL.PngImagePlugin import PngInfo

from card_data import (FORK_LABEL, FORK_URL, GRADE_KEY, JOINT_NOTICE, LABELS, LEGEND, MATERIALS_PREFIX,
                       QUAL_NOTE, QUESTIONS, REPLICATION_RULE, TOOL_LABEL, TOOL_URL, checked, forked, joint,
                       labels_for, masthead, materials, scorecard_groups, tracked)
from check_trace import read
from score_points import DIMENSIONS, outcome

WIDTH = 1456
SCALE = 2
ASSETS = Path(__file__).resolve().parents[1] / "assets"
WORDMARK = ASSETS / "pbd.png"
INK, MUTED, HAIR = "#2E2E2E", "#6B6960", "#E7E3DA"
OLIVE, RUST = "#7E8E67", "#BF7558"
CENTERS = (724, 958, 1148, 1326)
STATUSES = {"full": "Meets all three checks", "partial": "Falls short on a check",
            "failed": "Not replicated", "open": "Open"}


TITLE_SIZE = 22


@lru_cache(maxsize=128)
def _font(size, style):
    bold = ("arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf")
    candidates = {
        "normal": ("segoeui.ttf", "arial.ttf", "Arial.ttf", "DejaVuSans.ttf"),
        "bold": ("segoeuib.ttf", *bold),
        "medium": ("seguisb.ttf", "arial.ttf", "Arial.ttf", "DejaVuSans.ttf"),
        "headline": ("georgiab.ttf", "Georgia Bold.ttf", "DejaVuSerif-Bold.ttf", *bold),
    }
    themed_face = _theme_font(size, style)
    if themed_face:
        return themed_face
    for name in candidates[style]:
        try:
            return ImageFont.truetype(name, SCALE * size)
        except OSError:
            pass
    raise RuntimeError("Install Arial or DejaVu Sans in regular and bold for Pillow.")


# Fork theme (scdenney/does-it-hold-up). Inactive unless the extract names it.
# Cobalt marks a full result and Ochre a shortfall. Gold is too light on white.
THEMES = {"pixels-and-patterns": {
    "colors": ("#17171A", "#6E6E73", "#DDD6C4", "#1F4E9B", "#9A6B14"),
    # (file, face name inside a collection, size factor). The bundled serif has a small x-height.
    "fonts": {"headline": ((str(ASSETS / "fonts/EBGaramond-SemiBold.woff2"), None, 1.14),),
              "normal": (("Avenir Next.ttc", "Regular", 1),),
              "medium": (("Avenir Next.ttc", "Medium", 1),),
              "bold": (("Avenir Next.ttc", "Demi Bold", 1),)}}}
_THEME = None
_FACES = {}


def _theme_font(size, style):
    """Return the themed face, or None so the original candidates apply."""
    if not _THEME:
        return None
    for name, face, factor in THEMES[_THEME]["fonts"].get(style, ()):
        pixels = round(SCALE * size * factor)
        try:
            if face is None:
                return ImageFont.truetype(name, pixels)
            if (name, face) not in _FACES:
                # A collection orders its faces differently across system versions.
                _FACES[name, face] = next((i for i in range(24)
                                           if ImageFont.truetype(name, 20, index=i).getname()[1] == face))
            return ImageFont.truetype(name, pixels, index=_FACES[name, face])
        except (OSError, StopIteration):
            continue
    return None


@contextmanager
def themed(name):
    """Draw with a named palette and fonts, then restore the original look."""
    global INK, MUTED, HAIR, OLIVE, RUST, _THEME
    saved = (INK, MUTED, HAIR, OLIVE, RUST, _THEME)
    INK, MUTED, HAIR, OLIVE, RUST = THEMES[name]["colors"]
    _THEME = name
    _font.cache_clear()
    try:
        yield
    finally:
        INK, MUTED, HAIR, OLIVE, RUST, _THEME = saved
        _font.cache_clear()


def _width(value, size, style="normal"):
    return _font(size, style).getlength(value) / SCALE


def _fit(value, size, style, width, minimum=16):
    for pts in range(size, minimum - 1, -1):
        if _width(value, pts, style) <= width:
            return pts
    raise ValueError("Shorten the reviewed label so it fits the scorecard.")


def _title_lines(title):
    """Wrap long titles at a common size, including unbroken strings."""
    width = 424
    lines = []
    for word in title.split():
        if lines and _width(lines[-1] + " " + word, TITLE_SIZE, "bold") <= width:
            lines[-1] += " " + word
            continue
        while _width(word, TITLE_SIZE, "bold") > width:
            end = 1
            while _width(word[:end+1], TITLE_SIZE, "bold") <= width:
                end += 1
            lines.append(word[:end])
            word = word[end:]
        lines.append(word)
    return lines, TITLE_SIZE


def _pixels(*xy):
    return tuple(round(v * SCALE) for v in xy)


def _grid(count):
    """Keep claim dots legible even when a title needs more than one line of dots."""
    available = 350
    step = min(29, max(16, available // max(count, 1)))
    while step > 12 and ceil(count / (available // step)) * step > 48:
        step -= 1
    columns = available // step
    return step, columns, ceil(count / columns) * step


def _statuses(paper):
    return [outcome(c["points"]) for c in paper["claims"] if c["main"]]


class ImageTooTall(ValueError):
    """The requested PNG would exceed the safe single-image dimensions."""


def footer_lines(data, roomy):
    """Keep the invitation on the last line and reserve space for the logo."""
    left = 58 if roomy else 40
    rows = []
    source = materials(data)
    if source:
        name, url = source
        label = [(MATERIALS_PREFIX, "normal"), (name, "bold"), (":", "normal")]
        address = url[8:]
        # The logo extends above the last baseline. Keep wrapped links clear of it.
        width = WIDTH - 2 * left - 295
        # Give long addresses their own line instead of clipping them in the PNG.
        if (sum(_width(s, 16, style) for s, style in label) > 566 - left - 15
                or _width(address, 16) > WIDTH - left - 566 - 295):
            rows.append((label, ""))
            while address:
                end = min(len(address), 150)
                while _width(address[:end], 16) > width:
                    end -= 1
                rows.append(([], address[:end]))
                address = address[end:]
        else:
            rows.append((label, address))
    if data.get("review") == "external-pilot":
        rows.append(([("External pilot · No author review", "medium")], ""))
    if joint(data) and any(p["authorship"] == "coauthored" for p in data["papers"]):
        # A shared image travels without the page, so it carries the statement itself.
        rows.append(([(JOINT_NOTICE, "normal")], ""))
    if forked(data):
        rows.append(([(FORK_LABEL, "medium")], FORK_URL[8:]))
    rows.append(([(TOOL_LABEL, "medium")], TOOL_URL[8:]))
    return rows


class _Card:
    def __init__(self, height, roomy):
        if height > 32767:
            raise ImageTooTall("This PNG would exceed 32,767 pixels. Use the five most recent titles.")
        self.roomy = roomy
        self.left = 58 if roomy else 40
        self.right = WIDTH - self.left
        self.span = self.right - self.left
        self.image = Image.new("RGB", (WIDTH, height), "white")
        self.y = 0

    def start(self, height):
        # Supersample one section at a time so long portfolios use bounded scratch space.
        self.block = Image.new("RGB", _pixels(WIDTH, height), "white")
        self.pen = ImageDraw.Draw(self.block)

    def finish(self, rule=None):
        height = self.block.height // SCALE
        if rule:
            self.line(self.left, height-1, self.right, height-1, rule, 2 if rule == INK else 1)
        self.image.paste(self.block.resize((WIDTH, height), Image.Resampling.LANCZOS), (0, self.y))
        self.y += height

    def line(self, x1, y1, x2, y2, color, width):
        self.pen.line(_pixels(x1, y1, x2, y2), fill=color, width=round(width * SCALE))

    def write(self, x, y, value, size, style="normal", fill=None, align="l", width=None, center=False):
        fill = INK if fill is None else fill
        if width:
            size = _fit(value, size, style, width)
        font = _font(size, style)
        if center:
            _, top, _, bottom = font.getbbox(value, anchor="ls")
            y -= (top + bottom) / (2*SCALE)
        self.pen.text(_pixels(x, y), value, font=font, fill=fill, anchor=align+"s")
        return _width(value, size, style)

    def dot(self, x, y, r, status):
        box = _pixels(x-r, y-r, x+r, y+r)
        if status == "full":
            self.pen.ellipse(box, OLIVE)
        elif status == "partial":
            self.pen.ellipse(box, "white", RUST, width=min(2*SCALE, round(r*SCALE/3)))
            self.pen.pieslice(box, 90, 270, fill=RUST)
        elif status == "failed":
            self.pen.ellipse(box, RUST)
            d = r * .44
            for k in (1, -1):
                self.line(x-d, y-k*d, x+d, y+k*d, "white", max(1, r*.22))
        else:
            self.pen.ellipse(box, "white", MUTED, width=round(r*SCALE/4))

    def dots(self, statuses, center, x=233):
        step, columns, height = _grid(len(statuses))
        for i, status in enumerate(statuses):
            row, col = divmod(i, columns)
            self.dot(x + col*step, center - height/2 + (row+.5)*step, step*.383, status)

    def questions(self, height, labels=LABELS, asked=QUESTIONS):
        self.start(height)
        center = height/2
        fields = [(name, question) for name, question in zip(labels[:3], asked, strict=True)]
        for size in range(21, 14, -1):
            widths = [_width(name, size, "bold") + 6 + _width(q, size) for name, q in fields]
            gap = (self.span - sum(widths)) / 4
            if gap >= 6:
                break
        else:
            raise ValueError("The three questions must fit on a single line.")
        x = self.left
        baseline = center + size*.33
        for i, ((name, q), width) in enumerate(zip(fields, widths)):
            end = x + self.write(x, baseline, name, size, "bold")
            self.write(end+6, baseline, q, size)
            if i < 2:
                sep = x + width + gap
                self.line(sep, center-13, sep, center+13, MUTED, 1)
                x = sep + gap
        self.finish()

    def header(self, height, byline, author):
        self.start(height)
        x, y = self.left, height/2 + 14
        with Image.open(ASSETS / "venn.png") as mark:
            logo = mark.convert("RGB").resize(_pixels(50, 47), Image.Resampling.LANCZOS)
            self.block.paste(logo, _pixels(x, height/2 - 24))
        x += 65
        x += self.write(x, y, "Does It Hold Up?", 42, "headline") + 38
        right = self.right
        prefix = byline.removesuffix(author) if author else byline
        for size in range(27, 15, -1):
            if _width(prefix, size) + _width(author, size, "bold") <= right - x:
                break
        else:
            raise ValueError("Shorten the author line to fit the scorecard.")
        self.write(right - _width(author, size, "bold"), y, prefix, size, fill=MUTED, align="r")
        if author:
            self.write(right, y, author, size, "bold", align="r")
        self.finish(INK)

    def headline(self, height, text):
        self.start(height)
        self.write(self.left, height/2-1, text, 46, "headline", width=self.span-4, center=True)
        self.finish(HAIR)

    def table_header(self, height, labels=LABELS):
        self.start(height)
        y = height/2
        self.write(self.left, y+9, "Average grades", 28, "headline", width=528)
        for x, name, space in zip(CENTERS, labels, (212, 176, 110, 130), strict=True):
            overall = name == "Overall"
            self.write(x, y+9, name, 23, "bold" if overall else "medium",
                       INK if overall else MUTED, "m", width=space)
        self.finish(INK)

    def grades(self, y, summary, group):
        for x, key in zip(CENTERS, (*DIMENSIONS, "overall"), strict=True):
            value = summary[key]["grade"]
            last = key == "overall"
            size = 23 if value == "Open" else (35 if last or group else 33)
            self.write(x, y, value, size, "bold" if last else "medium",
                       MUTED if value == "Open" else INK, "m", width=99, center=True)

    def group(self, height, group, recent=""):
        self.start(height)
        # The solo summary doubles as the heading for the paper rows below it.
        solo = group["label"] == "Solo-authored" or group.get("kind") == "list"
        mid = height/2 - (14 if solo and recent else 0)
        end = self.left + self.write(self.left, mid, group["label"], 28, "bold",
                                     width=(236 if solo else 256)-self.left, center=True)
        if solo:
            x = end + 10
            self.pen.line(_pixels(x, mid-4, x+7, mid+3, x+14, mid-4), MUTED, 3*SCALE, joint="curve")
            if recent:
                self.write(self.left, mid+32, recent, 19, "medium", MUTED, width=218, center=True)
        top = height/2 - (ceil(len(group["marks"])/20)-1)*8
        for j, status in enumerate(group["marks"]):
            r, c = divmod(j, 20)
            self.dot(274+c*16, top+r*16, 6, status)
        self.grades(height/2, group["scores"], True)
        self.finish(HAIR)

    def section(self, height, label, recent):
        self.start(height)
        y = height/2+10
        self.write(self.left, y, label, 31, "headline")
        if recent:
            self.write(self.right, y, recent, 24, "medium", MUTED, "r")
        self.finish(INK)

    def paper(self, height, paper, summary, lines, size, last, *, year_under_journal=False):
        self.start(height)
        statuses = _statuses(paper)
        grid_height = _grid(len(statuses))[2]
        base = height/2 - 8 - (len(lines)-1)*15 - (grid_height-29)/2
        journal = self.left
        if year_under_journal:
            # Reduce the indent if a wider journal abbreviation would touch the title.
            width = max(_width(paper.get("abbrev", ""), 21, "medium"),
                        _width(paper["year"], 20, "medium"))
            journal = min(self.left+24, 139-min(79, width))
        if paper.get("abbrev"):
            self.write(journal, base, paper["abbrev"], 21, "medium", MUTED, width=79)
        for i, line in enumerate(lines):
            y = base + 30*i
            x = 146 + self.write(146, y, line, size, "bold") + 11
        self.pen.line(_pixels(x, y-15, x+7, y-8, x, y-1), MUTED, 3*SCALE, joint="curve")
        self.write(journal if year_under_journal else 146, (base if year_under_journal else y)+32.5,
                   paper["year"], 20, "medium", MUTED, width=70, center=True)
        self.dots(statuses, y+18+grid_height/2, x=157 if year_under_journal else 233)
        if paper.get("coauthors") and year_under_journal:
            step, columns, _ = _grid(len(statuses))
            start = 157 + min(len(statuses), columns)*step + 4
            self.write(start, y+18+grid_height/2, paper["coauthors"], 19, "medium", MUTED,
                       width=max(80, 640-start), center=True)
        self.grades(height/2, summary, False)
        self.finish(INK if last else HAIR)

    def key(self, height, has_open, names=LEGEND):
        self.start(height)
        y = height/2
        fields = [k for k in names if k != "open" or has_open]
        lead = "One dot per main result"
        for size in range(24, 15, -1):
            lengths = [40 + _width(names[k], size) for k in fields]
            spacing = (self.span - _width(lead, size, "medium") - sum(lengths))/len(fields)
            if spacing >= 20:
                break
        x = self.left + self.write(self.left, y+8, lead, size, "medium")
        for key, size_x in zip(fields, lengths):
            x += spacing
            self.dot(x+12, y, size/2, key)
            self.write(x+40, y+8, names[key], size)
            x += size_x
        self.finish()

    def grade_key(self, height):
        self.start(height)
        for size in range(23, 15, -1):
            lengths = [_width(g, size, "bold")+9+_width(t, size) for g, t in GRADE_KEY]
            spacing = (self.span-sum(lengths))/(len(lengths)-1)
            if spacing >= 12:
                break
        x = self.left
        for (grade, text), length in zip(GRADE_KEY, lengths, strict=True):
            end = x + self.write(x, height/2, grade, size, "bold", center=True)
            self.write(end+9, height/2, text, size, center=True)
            x += length + spacing
        self.finish()

    def definition(self, height, text=REPLICATION_RULE):
        self.start(height)
        self.write(self.left, height/2, text, 22, width=self.span, center=True)
        self.finish(HAIR)

    def footer(self, height, lines):
        self.start(height)
        for i, (label, address) in enumerate(lines):
            y = 51 + 44*i
            x = self.left
            if label:
                space = self.span
                if address:
                    space = 504 if i == len(lines) - 1 else 566 - x - 15
                for size in range(22, 15, -1):
                    if sum(_width(s, size, style) for s, style in label) <= space:
                        break
                else:
                    raise ValueError("Use a shorter approved materials_name for the scorecard.")
                for s, style in label:
                    x += self.write(x, y, s, size, style)
            if address:
                x = 566 if label else self.left
                space = self.right - x - 295
                length = self.write(x, y, address, 23, fill=MUTED, width=space)
                self.line(x, y+9, x+length, y+9, MUTED, 1)
        with Image.open(WORDMARK) as source:
            mark = source.convert("RGBA")
            mark.thumbnail(_pixels(260, 46), Image.Resampling.LANCZOS)
            self.block.paste(mark, (self.right*SCALE-mark.width, y*SCALE-mark.height), mark)
        self.finish()


def _alt(name, summary, statuses=(), labels=LABELS):
    grades = ", ".join(f"{shown} {summary[label.lower()]['grade']}" for shown, label in zip(labels, LABELS))
    stop = "" if name.endswith((".", "!", "?")) else "."
    text = f"{name}{stop} {grades}."
    if statuses:
        text += " Claims in order. " + ". ".join(STATUSES[k] for k in statuses) + "."
    return text


def render(data, *, locations="", solo=False, recent=False, roomy=False):
    """Use the same scope and claim counts as the interactive scorecard."""
    rows = checked(data)
    if data.get("theme") and data["theme"] != _THEME:
        with themed(data["theme"]):
            return render(data, locations=locations, solo=solo, recent=recent, roomy=roomy)
    if tracked(data, rows) and not solo:
        return _render_tracked(data, rows, recent=recent, roomy=roomy)
    visible, summaries = scorecard_groups(data, rows, solo=solo)
    pilot = data.get("review") == "external-pilot"
    # A title limit never changes the inputs used for the group summaries.
    papers = visible[:5] if recent and not pilot else visible
    hint = "Most recent papers" if len(papers) < len(visible) else ""
    total = summaries[0]["scores"]
    title = summaries[0]["headline"]
    has_open = bool(total["fully_replicated"]["open"])
    byline = masthead(data)
    author = data.get("author", "")
    header = 116 if roomy else 98
    table = 94 if roomy else 78
    section = (88 if roomy else 71) if papers and pilot else 0
    display, checks, band, key, grades = (106, 78, 74, 78, 68) if roomy else (92, 66, 64, 66, 56)
    footer_rows = footer_lines(data, roomy)
    footer = (84 if roomy else 74) + 44*(len(footer_rows)-1)
    heights = [max(112 if roomy else 94, 24 + 16*ceil(len(g["marks"])/20)) for g in summaries]
    layout = []
    for p, summary in papers:
        lines, pts = _title_lines(p["name"])
        grid = _grid(len(_statuses(p)))[2]
        height = (116 if roomy else 101) + 30*(len(lines)-1) + max(0, grid-29)
        layout.append((height, p, summary, lines, pts))
    size = (header + display + checks + band + table + sum(heights) + section
            + sum(row[0] for row in layout) + key + grades + footer)
    card = _Card(size, roomy)
    card.header(header, byline, author if author and byline.endswith(author) else "")
    card.headline(display, title)
    card.questions(checks)
    card.definition(band)
    card.table_header(table)
    alt = [f"Does It Hold Up? {byline}.", title + "."]
    alt.extend(f"{label}. {q}" for label, q in zip(LABELS[:3], QUESTIONS, strict=True))
    alt.extend((REPLICATION_RULE, "Average grades."))
    for height, group in zip(heights, summaries, strict=True):
        card.group(height, group, hint)
        alt.append(_alt(group["label"], group["scores"]) + " " + group["alt"] + ".")
    if papers:
        if pilot:
            card.section(section, "Selected papers", "")
            alt.append("Selected papers.")
        else:
            alt.append(hint + "." if hint else "")
        for i, row in enumerate(layout):
            card.paper(*row, i == len(layout)-1, year_under_journal=True)
            _, p, summary, _, _ = row
            name = " ".join(part for part in (p["year"], p.get("abbrev"), p["name"]) if part)
            alt.append(_alt(name, summary, _statuses(p)))
    card.key(key, has_open)
    alt.append("One dot per main result. Solid circle = Fully replicated. "
               "Half circle = Partially replicated. Crossed circle = Not replicated.")
    if has_open:
        alt.append("Empty circle = Open.")
    card.grade_key(grades)
    alt.append(". ".join(f"{g} {text}" for g, text in GRADE_KEY) + ".")
    if not total["overall"]["assessed"]:
        alt.append("Awaiting evidence.")
    elif total["pending"]:
        alt.append("Some checks are still open.")
    card.footer(footer, footer_rows)
    source = materials(data)
    if source:
        alt.append(f"{MATERIALS_PREFIX}{source[0]}: {source[1]}")
    if pilot:
        alt.append("External pilot · No author review")
    if forked(data):
        alt.append(f"{FORK_LABEL} {FORK_URL}")
    alt.append(f"{TOOL_LABEL} {TOOL_URL}")
    card.image.info["Audit date"] = data["date"]
    return card.image, "\n".join(alt)


def _render_tracked(data, rows, *, recent=False, roomy=False):
    """Fork layout: one listed group per track, each followed by its own papers."""
    _, summaries = scorecard_groups(data, rows)
    byline = masthead(data)
    author = data.get("author", "")
    header = 116 if roomy else 98
    table = 94 if roomy else 78
    section = 88 if roomy else 71
    display, checks, band, key, grades = (106, 78, 74, 78, 68) if roomy else (92, 66, 64, 66, 56)
    footer_rows = footer_lines(data, roomy)
    footer = (84 if roomy else 74) + 44*(len(footer_rows)-1)
    first = summaries[0]
    labels, asked, rule, names = labels_for(first["papers"][0][0])
    steps = [(header, lambda c: c.header(header, byline, author if author and byline.endswith(author) else "")),
             (display, lambda c: c.headline(display, first["headline"])),
             (checks, lambda c: c.questions(checks, labels, asked)),
             (band, lambda c: c.definition(band, rule)),
             (table, lambda c: c.table_header(table, labels))]
    alt = [f"Does It Hold Up? {byline}.", first["headline"] + "."]
    alt.extend(f"{label}. {q}" for label, q in zip(labels[:3], asked, strict=True))
    alt.extend((rule, "Average grades."))
    for n, group in enumerate(summaries):
        own, own_asked, own_rule, own_legend = labels_for(group["papers"][0][0])
        if n:
            # A later track brings its own headline, column names, questions and rule.
            steps += [(section, lambda c, g=group: c.section(section, g["label"] + " track", g["headline"])),
                      (table, lambda c, o=own: c.table_header(table, o)),
                      (checks, lambda c, o=own, q=own_asked: c.questions(checks, o, q)),
                      (band, lambda c, r=own_rule: c.definition(band, r))]
            alt.append(f"{group['label']} track. {group['headline']}.")
            alt.extend(f"{label}. {q}" for label, q in zip(own[:3], own_asked, strict=True))
            alt.append(own_rule)
        if own is not LABELS:
            alt.append(QUAL_NOTE)
        members = group["papers"]
        shown = members[:5] if recent else members
        hint = "Most recent papers" if len(shown) < len(members) else ""
        height = max(112 if roomy else 94, 24 + 16*ceil(len(group["marks"])/20))
        steps.append((height, lambda c, h=height, g=group, t=hint: c.group(h, g, t)))
        alt.append(_alt(group["label"], group["scores"], labels=own) + " " + group["alt"] + ".")
        if hint:
            alt.append(hint + ".")
        for i, (p, summary) in enumerate(shown):
            lines, pts = _title_lines(p["name"])
            grid = _grid(len(_statuses(p)))[2]
            row = (116 if roomy else 101) + 30*(len(lines)-1) + max(0, grid-29)
            last = i == len(shown)-1
            steps.append((row, lambda c, a=(row, p, summary, lines, pts, last):
                          c.paper(*a, year_under_journal=True)))
            name = " ".join(part for part in (p["year"], p.get("abbrev"), p["name"], p.get("coauthors")) if part)
            text = _alt(name, summary, labels=own)
            marks = _statuses(p)
            if marks:
                words = {"full": "Meets all three checks", "partial": "Falls short on a check",
                         "failed": own_legend["failed"], "open": "Open"}
                text += " Claims in order. " + ". ".join(words[k] for k in marks) + "."
            alt.append(text)
    has_open = any(g["scores"]["fully_replicated"]["open"] for g in summaries)
    card = _Card(sum(h for h, _ in steps) + key + grades + footer, roomy)
    for _, draw in steps:
        draw(card)
    # The key uses the words of the leading track. A later track states its own rule above its rows.
    card.key(key, has_open, names)
    alt.append(f"One dot per main result. Solid circle = {names['full']}. "
               f"Half circle = {names['partial']}. Crossed circle = {names['failed']}.")
    if has_open:
        alt.append("Empty circle = Open.")
    card.grade_key(grades)
    alt.append(". ".join(f"{g} {text}" for g, text in GRADE_KEY) + ".")
    if any(g["scores"]["pending"] for g in summaries):
        alt.append("Some checks are still open.")
    card.footer(footer, footer_rows)
    source = materials(data)
    if source:
        alt.append(f"{MATERIALS_PREFIX}{source[0]}: {source[1]}")
    if any(label and label[0][0] == JOINT_NOTICE for label, _ in footer_rows):
        alt.append(JOINT_NOTICE)
    alt.append(f"{FORK_LABEL} {FORK_URL}")
    alt.append(f"{TOOL_LABEL} {TOOL_URL}")
    card.image.info["Audit date"] = data["date"]
    return card.image, "\n".join(alt)


def save_png(image, alt, destination):
    """Carry the same Unicode description in saved and downloadable scorecards."""
    metadata = PngInfo()
    metadata.add_itxt("Description", alt)
    if "Audit date" in image.info:
        metadata.add_text("Audit date", image.info["Audit date"])
    image.save(destination, format="PNG", pnginfo=metadata)


def save_card(image, alt, path):
    path = Path(path)
    if path.suffix.lower() != ".png" or path.exists():
        raise ValueError("Provide a fresh PNG output path.")
    with path.open("xb") as f:
        save_png(image, alt, f)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("extract", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--solo", action="store_true", help="Show only the solo paper summary")
    parser.add_argument("--recent", action="store_true", help="List only the five most recent solo papers")
    parser.add_argument("--roomy", action="store_true", help="Increase margins and row spacing")
    args = parser.parse_args()
    save_card(*render(read(args.extract), solo=args.solo, recent=args.recent, roomy=args.roomy),
              args.output)
