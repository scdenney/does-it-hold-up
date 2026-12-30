"""Render matching Markdown and multipage US Letter errata from reviewed prose."""
from datetime import date
from functools import lru_cache
import os
from pathlib import Path
import re
from xml.sax.saxutils import escape

from reportlab import __file__ as reportlab_file
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table

from card_data import check_public_text
from check_package import SIGNS, require, text as has_text

INK = "#202932"
GRAY = "#47535B"
ACCENT = "#315D69"
WIDTH = 494
HEADING = "What the evidence supports"
CHECKS = {
    "R1": ("Reproducibility", "Do the reported results and labels match the original analysis?"),
    "R2": ("Robustness", "Does the finding hold under other reasonable analyses?"),
    "R3": ("Rigor of inference", "Does the evidence justify the conclusion?"),
}
# Fork: the same three slots, named for sources in place of data.
QUAL_CHECKS = {
    "R1": ("Traceability", "Can the cited evidence be found, and does it say what the paper reports?"),
    "R2": ("Corroboration", "Does the claim hold against other sources and readings?"),
    "R3": CHECKS["R3"],
}
MONTHS = "January February March April May June July August September October November December".split()


@lru_cache(None)
def fonts():
    # Use the scorecard typefaces when available. Never redistribute system fonts.
    choices = [
        (Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts", "georgia georgiab segoeui segoeuib"),
        (Path("/System/Library/Fonts/Supplemental"), "Georgia Georgia_Bold Arial Arial_Bold"),
        (Path("/usr/share/fonts/truetype/dejavu"), "DejaVuSerif DejaVuSerif-Bold DejaVuSans DejaVuSans-Bold"),
        (Path(reportlab_file).parent / "fonts", "Vera VeraBd Vera VeraBd"),
    ]
    for folder, names in choices:
        paths = [folder / (name.replace("_", " ") + ".ttf") for name in names.split()]
        if folder.is_absolute() and all(path.is_file() for path in paths):
            for key, path in zip(("G", "GB", "S", "SB"), paths):
                pdfmetrics.registerFont(TTFont(key, str(path)))
            return
    raise ValueError("Install Georgia and Segoe UI or DejaVu Serif and Sans with bold faces")


def para(text, size=11, leading=16, font="G", color=INK):
    return Paragraph(escape(text), ParagraphStyle("errata", fontName=font, fontSize=size,
                     leading=leading, textColor=HexColor(color)))


def issue_line(names, location):
    """Keep the check labels and source together. Wrap a long source on its own line."""
    length = pdfmetrics.stringWidth(names, "SB", 9.6) + pdfmetrics.stringWidth("  ·  " + location, "S", 9.6)
    separator = "  ·  " if length < WIDTH - 2 else "<br/>"
    content = (f'<font name="SB" color="{ACCENT}">{escape(names)}</font>'
               f'{separator}{escape(location)}')
    return Paragraph(content, ParagraphStyle("source", fontName="S", fontSize=9.6,
                     leading=13, textColor=HexColor(GRAY)))


def grid(rows):
    columns = len(rows[0])
    size = 9.4 if columns <= 3 else 8.7
    widths = [max(pdfmetrics.stringWidth(row[i], "SB" if k == 0 else "S", size)
                  for k, row in enumerate(rows)) + 12 for i in range(columns)]
    extra = (WIDTH - sum(widths)) / columns
    require(extra >= 0, "Split a wide table or shorten its headers before export")
    return Table(rows, repeatRows=1, colWidths=[w + extra for w in widths], style=[
        ("FONTNAME", (0, 0), (-1, -1), "S"), ("FONTSIZE", (0, 0), (-1, -1), size),
        ("FONTNAME", (0, 0), (-1, 0), "SB"), ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("LINEBELOW", (0, 0), (-1, -1), .45, HexColor("#BDCBCD")),
        ("TEXTCOLOR", (0, 0), (-1, -1), HexColor(INK)),
        ("BACKGROUND", (0, 0), (-1, 0), HexColor("#EAF0F1")),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5)])


def draw(parts, canvas=None):
    y = 739
    for obj, gap in parts:
        if obj is not None:
            y -= obj.wrap(WIDTH, 780)[1]
            if canvas:
                obj.drawOn(canvas, 59, y)
        y -= gap
    return y


def split_tables(parts, heading, intro):
    """Keep short entries together. Repeat the issue, source and headers on long tables."""
    continuation = [(para(heading + " (continued)", 12.4, 16, "GB"), 2), parts[1]]
    block = []
    # Allow room for the section heading, block spacing and page footer.
    bottom = 49 + 22 + 9
    first = bottom + (draw([]) - draw(intro)) if draw(parts) < bottom else bottom
    for obj, gap in parts:
        if isinstance(obj, Table):
            while draw(block + [(obj, gap)]) < first:
                split = obj.split(WIDTH, draw(block) - first - gap)
                if not split and first > bottom:
                    first = bottom
                    continue
                if split:
                    section, obj = split
                    block.append((section, gap))
                else:
                    require(len(block) > len(continuation),
                            "Shorten the table header or issue heading before export")
                yield block + [(None, 9)]
                block = continuation.copy()
                first = bottom
        block.append((obj, gap))
    yield block + [(None, 9)]


def paginate(top, blocks):
    """Keep each correction or table segment together. Balance successive pages."""
    @lru_cache(None)
    def page(start, end):
        parts = top[:] if start == 0 else []
        for i in range(start, end):
            category, block = blocks[i]
            if i == start or category != blocks[i-1][0]:
                parts += [(None, 5 if i != start else 0), (para(category.upper(), 10, 14, "SB", ACCENT), 8)]
            parts += block
        return parts

    count = len(blocks)
    require(draw(top) >= 49, "Shorten the first-page summary")
    if not count:
        return [top]
    costs = {count: (0, [])}
    for start in reversed(range(count)):
        choices = []
        for end in range(start + 1, count + 1):
            room = draw(page(start, end)) - 49
            if room < 0:
                break
            loss, tail = costs[end]
            choices.append((600000 + room**2 * (.58 if end == count else 1) + loss, [(start, end)] + tail))
        if not choices and start == 0 and top:
            # Allow a long first entry to start on the second page.
            return [top] + paginate([], blocks)
        require(choices, "Shorten the long explanation or split it into separate issues")
        costs[start] = min(choices)
    return [page(i, j) for i, j in costs[0][1]]


def credit_blocks(credit):
    """Keep a short credit together and split a long one under repeated headings."""
    require(has_text(credit) and not re.search(r"[\x00-\x1f<>]|\]\(", credit),
            "Supply the data credit as one plain-text paragraph")
    check_public_text(credit)
    require(not any(re.search(SIGNS[key], credit, re.I) for key in ("local_path", "possible_secret")),
            "Remove private paths or credentials from the data credit")
    room = draw([]) - 49 - 22  # Page footer and section heading.
    paragraph = para(credit, 10.4, 14, "S", GRAY)
    while paragraph.wrap(WIDTH, room)[1] > room:
        pieces = paragraph.split(WIDTH, room)
        require(len(pieces) == 2, "Check the data credit for unreadable text")
        first, paragraph = pieces
        yield "Data source", [(first, 0)]
    yield "Data source", [(paragraph, 0)]


def render(meta, summary, entries, folder):
    fonts()
    checks = QUAL_CHECKS if meta.get("track") == "qualitative" else CHECKS
    stamp = date.fromisoformat(meta["as_of"])
    day = f"{stamp.day} {MONTHS[stamp.month - 1]} {stamp.year}"
    title, author, journal, doi = (meta[k] for k in ("title", "author", "journal", "doi"))
    url = "https://doi.org/" + doi if doi else ""
    label = author + " · " + journal
    md = ["# Errata", "**Audit date** · " + day, "## " + title,
          label + (f" · [{doi}]({url})" if url else ""), "## " + HEADING, summary]
    top = [(para(title, 18.7, 23, "GB"), 9), (para(label, 10.4, 14, "S", GRAY), 1 if url else 16)]
    if url:
        top.append((para(url, 10, 13, "S", ACCENT), 16))
        bottom = draw(top) + 16
    top += [(para(HEADING.upper(), 10, 14, "SB", ACCENT), 6), (para(summary), 12)]
    if entries:
        md.append("\n".join(f"- **{name}** · {meaning}" for name, meaning in checks.values()))
        key = Table(list(checks.values()), colWidths=[105, WIDTH - 105], style=[
            ("FONTNAME", (0, 0), (-1, -1), "S"), ("FONTNAME", (0, 0), (0, -1), "SB"),
            ("FONTSIZE", (0, 0), (-1, -1), 9.6), ("LEADING", (0, 0), (-1, -1), 12.5),
            ("TEXTCOLOR", (0, 0), (-1, -1), HexColor(GRAY)),
            ("TEXTCOLOR", (0, 0), (0, -1), HexColor(ACCENT)),
            ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2)])
        top.extend([(key, 16)])
    blocks = []
    for category, entry in entries:
        if not blocks or blocks[-1][0] != category:
            md.append("## " + category)
        heading, location, body = (entry[k] for k in ("heading", "location", "body"))
        names = " · ".join(checks[key][0] for key in entry["dimensions"])
        md.extend(["### " + heading, "**" + names + "** · *" + location + "*", body])
        parts = [(para(heading, 12.4, 16, "GB"), 2), (issue_line(names, location), 5)]
        parts += [(para(text), 6) for text in body.split("\n\n")]
        for rows in entry.get("tables", []):
            table = ["| " + " | ".join(cell.replace("|", r"\|") for cell in row) + " |" for row in rows]
            table.insert(1, "|:---|" + "---:|" * (len(rows[0]) - 1))
            md.append("\n".join(table))
            parts.append((grid(rows), 6))
        blocks.extend((category, block) for block in split_tables(parts, heading, top if not blocks else []))
    if "data_credit" in meta:
        blocks.extend(credit_blocks(meta["data_credit"]))
        md.extend(["## Data source", meta["data_credit"]])
    pages = paginate(top, blocks)
    (folder / "Errata.md").write_text("\n\n".join(md) + "\n", encoding="utf-8")
    canvas = Canvas(str(folder / "Errata.pdf"), pagesize=(612, 792), invariant=True)
    canvas.setAuthor(author)
    canvas.setTitle("Errata · " + title)
    for number, parts in enumerate(pages, 1):
        canvas.setFillColor(HexColor(INK))
        canvas.setFont("SB", 10)
        canvas.drawString(59, 754, "ERRATA")
        canvas.setFont("S", 9.7)
        running = "Audit date · " + day if number == 1 else author
        if pdfmetrics.stringWidth(running, "S", 9.7) <= WIDTH - 60:
            canvas.drawRightString(553, 754, running)
        canvas.setStrokeColor(HexColor(ACCENT))
        canvas.setLineWidth(1.15)
        canvas.line(59, 746, 553, 746)
        draw(parts, canvas)
        if number == 1 and url:
            width = min(WIDTH, pdfmetrics.stringWidth(url, "S", 10))
            canvas.linkURL(url, (59, bottom, 59 + width, bottom + 13), thickness=0)
        canvas.setFont("S", 9.5)
        canvas.setFillColor(HexColor(GRAY))
        require(pdfmetrics.stringWidth(journal, "S", 9.5) <= WIDTH - 50, "Shorten the journal label")
        canvas.drawString(59, 32, journal)
        canvas.drawRightString(553, 32, f"{number} / {len(pages)}")
        canvas.showPage()
    canvas.save()
