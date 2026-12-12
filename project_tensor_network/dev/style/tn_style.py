"""Shared visual style for every document the project generates.

Used by the project overview (docs/overview/) and the profiling report (dev/profiling/).

- Palette: pypalettes "X33" (dark teal, teal, light teal, stone, sand, copper).
- Type: Avenir Next for headings, labels and charts; Charter for body text. Both ship with
  macOS; elsewhere the PDF falls back to Helvetica and Times, and charts to DejaVu Sans.
- Building blocks: header band, footer, section heading, stat tiles, callout, data table.

Usage from a script::

    sys.path.insert(0, str(PROJECT_DIR / "dev" / "style"))
    import tn_style as style
"""

import os
from types import SimpleNamespace

from pypalettes import load_cmap
from reportlab.lib import colors
from reportlab.lib.colors import Color
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable, Paragraph, Spacer, Table, TableStyle

# ---------------------------------------------------------------- colours

DARK, TEAL, LIGHT_TEAL, STONE, SAND, COPPER = (
    hex_code[:7] for hex_code in load_cmap("X33").colors
)
LIGHT_STONE = "#EEF0E8"  # STONE mixed with white: zebra rows, tiles, callouts
INK = "#1E2B30"  # body text
MUTED = "#5A6A70"  # captions, footer


def color(hex_code: str) -> Color:
    """Return the reportlab colour for a "#RRGGBB" string."""
    return colors.HexColor(hex_code)


# ---------------------------------------------------------------- fonts

AVENIR_PATH = "/System/Library/Fonts/Avenir Next.ttc"
CHARTER_PATH = "/System/Library/Fonts/Supplemental/Charter.ttc"


def _register_fonts() -> dict[str, str]:
    """Register Avenir Next and Charter; fall back to the standard PDF fonts if missing."""
    faces = [
        ("Sans", AVENIR_PATH, 7),
        ("Sans-Medium", AVENIR_PATH, 5),
        ("Sans-Demi", AVENIR_PATH, 2),
        ("Sans-Bold", AVENIR_PATH, 0),
        ("Serif", CHARTER_PATH, 0),
        ("Serif-Italic", CHARTER_PATH, 1),
        ("Serif-Bold", CHARTER_PATH, 3),
        ("Serif-BoldItalic", CHARTER_PATH, 2),
    ]
    try:
        for name, path, index in faces:
            pdfmetrics.registerFont(TTFont(name, path, subfontIndex=index))
    except Exception:  # fonts not installed (not on macOS)
        return {
            "sans": "Helvetica",
            "sans_medium": "Helvetica",
            "sans_demi": "Helvetica-Bold",
            "sans_bold": "Helvetica-Bold",
            "serif": "Times-Roman",
        }
    pdfmetrics.registerFontFamily(
        "Serif",
        normal="Serif",
        bold="Serif-Bold",
        italic="Serif-Italic",
        boldItalic="Serif-BoldItalic",
    )
    pdfmetrics.registerFontFamily(
        "Sans", normal="Sans", bold="Sans-Demi", italic="Sans", boldItalic="Sans-Demi"
    )
    return {
        "sans": "Sans",
        "sans_medium": "Sans-Medium",
        "sans_demi": "Sans-Demi",
        "sans_bold": "Sans-Bold",
        "serif": "Serif",
    }


FONTS = _register_fonts()

# ---------------------------------------------------------------- page geometry

PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 2.0 * cm
TEXT_WIDTH = PAGE_WIDTH - 2 * MARGIN
HEADER_HEIGHT = 6.2 * cm

# ---------------------------------------------------------------- text styles

_body = ParagraphStyle(
    "body",
    fontName=FONTS["serif"],
    fontSize=10.2,
    leading=14.6,
    textColor=color(INK),
    spaceAfter=6,
)
_cell = ParagraphStyle(
    "cell", fontName=FONTS["serif"], fontSize=8.9, leading=11.6, textColor=color(INK)
)

TEXT = SimpleNamespace(
    body=_body,
    # First paragraph of a document: larger, dark.
    lead=ParagraphStyle(
        "lead", parent=_body, fontSize=12.2, leading=17.5, textColor=color(DARK), spaceAfter=10
    ),
    # A paragraph that must stay on the same page as what follows it (a table, a chart).
    intro=ParagraphStyle("intro", parent=_body, keepWithNext=1),
    heading=ParagraphStyle(
        "heading",
        fontName=FONTS["sans_demi"],
        fontSize=13.5,
        leading=17,
        textColor=color(DARK),
        spaceBefore=12,
        spaceAfter=1,
        keepWithNext=1,
    ),
    # Small copper label above a heading.
    kicker=ParagraphStyle(
        "kicker",
        fontName=FONTS["sans_demi"],
        fontSize=7.6,
        leading=10,
        textColor=color(COPPER),
        spaceBefore=12,
        keepWithNext=1,
    ),
    bullet=ParagraphStyle(
        "bullet",
        parent=_body,
        leftIndent=13,
        bulletIndent=0,
        spaceAfter=3.5,
        bulletFontName=FONTS["sans_bold"],
        bulletColor=color(TEAL),
    ),
    caption=ParagraphStyle(
        "caption",
        fontName=FONTS["sans"],
        fontSize=8,
        leading=10.5,
        textColor=color(MUTED),
        spaceBefore=3,
        spaceAfter=4,
    ),
    callout=ParagraphStyle(
        "callout", parent=_body, fontSize=10.4, leading=15, textColor=color(DARK), spaceAfter=0
    ),
    stat_number=ParagraphStyle(
        "stat_number", fontName=FONTS["sans_bold"], fontSize=21, leading=24, textColor=color(TEAL)
    ),
    stat_label=ParagraphStyle(
        "stat_label", fontName=FONTS["sans"], fontSize=8.4, leading=11, textColor=color(DARK)
    ),
    cell=_cell,
    cell_label=ParagraphStyle(
        "cell_label", parent=_cell, fontName=FONTS["sans_medium"], textColor=color(DARK)
    ),
    cell_number=ParagraphStyle(
        "cell_number",
        fontName=FONTS["sans"],
        fontSize=8.6,
        leading=11.6,
        textColor=color(INK),
        alignment=2,  # right
    ),
    cell_header=ParagraphStyle(
        "cell_header",
        fontName=FONTS["sans_demi"],
        fontSize=8.2,
        leading=10.5,
        textColor=colors.white,
    ),
)


def paragraph(text: str, text_style: ParagraphStyle = _body) -> Paragraph:
    """Return a paragraph of reportlab mini-HTML text (<b>, <i>, <super>, <font>)."""
    return Paragraph(text, text_style)


def bullets(*items: str) -> list[Paragraph]:
    """Return one bullet-point paragraph per item."""
    return [Paragraph(item, TEXT.bullet, bulletText="•") for item in items]


# ---------------------------------------------------------------- building blocks


def _padding(left: float, right: float, top: float, bottom: float) -> list[tuple]:
    """Return table-style commands that set the padding of every cell."""
    return [
        ("LEFTPADDING", (0, 0), (-1, -1), left),
        ("RIGHTPADDING", (0, 0), (-1, -1), right),
        ("TOPPADDING", (0, 0), (-1, -1), top),
        ("BOTTOMPADDING", (0, 0), (-1, -1), bottom),
    ]


def section(label: str, title: str) -> list[Flowable]:
    """Return a section heading: a copper label, a dark title and a short sand rule.

    All three stay on the same page as whatever follows them.
    """
    rule = Table([[""]], colWidths=[1.6 * cm], rowHeights=[2.2])
    rule.setStyle(
        TableStyle([("BACKGROUND", (0, 0), (-1, -1), color(SAND)), *_padding(0, 0, 0, 0)])
    )
    rule.hAlign = "LEFT"
    rule.keepWithNext = 1
    gap = Spacer(1, 6)
    gap.keepWithNext = 1
    return [paragraph(label.upper(), TEXT.kicker), paragraph(title, TEXT.heading), rule, gap]


def callout(text: str, accent: str = COPPER) -> Table:
    """Return a highlighted box with a coloured bar on its left."""
    box = Table([[paragraph(text, TEXT.callout)]], colWidths=[TEXT_WIDTH])
    box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), color(LIGHT_STONE)),
                ("LINEBEFORE", (0, 0), (0, -1), 3.2, color(accent)),
                *_padding(12, 12, 8, 9),
            ]
        )
    )
    return box


def stat_tiles(items: list[tuple[str, str]]) -> Table:
    """Return a row of tiles, each a big number above a short explanation.

    Args:
        items: (number, explanation) pairs; up to three fit the page width.
    """
    gap = 0.35 * cm
    tile_width = (TEXT_WIDTH - (len(items) - 1) * gap) / len(items)
    cells, widths = [], []
    for index, (number, explanation) in enumerate(items):
        tile = Table(
            [[paragraph(number, TEXT.stat_number)], [paragraph(explanation, TEXT.stat_label)]],
            colWidths=[tile_width - 0.5 * cm],
        )
        tile.setStyle(TableStyle(_padding(0, 0, 0, 2)))
        cells.append(tile)
        widths.append(tile_width)
        if index < len(items) - 1:
            cells.append("")
            widths.append(gap)

    row = Table([cells], colWidths=widths)
    commands = [("VALIGN", (0, 0), (-1, -1), "TOP"), *_padding(10, 6, 9, 10)]
    for column in range(0, len(cells), 2):  # tiles are the even columns; odd ones are gaps
        commands.append(("BACKGROUND", (column, 0), (column, 0), color(LIGHT_STONE)))
        commands.append(("LINEABOVE", (column, 0), (column, 0), 2.4, color(TEAL)))
    row.setStyle(TableStyle(commands))
    return row


def data_table(
    rows: list[list[str]],
    column_widths: list[float],
    label_column: bool = True,
    numeric_columns: tuple[int, ...] = (),
) -> Table:
    """Return a table with a dark header row and zebra-striped body rows.

    Args:
        rows: header row first, then the body rows; cells are mini-HTML strings.
        column_widths: one width per column, in points.
        label_column: show the first column in the sans label face.
        numeric_columns: indices of right-aligned numeric columns.
    """

    def cell_style(column: int) -> ParagraphStyle:
        if column in numeric_columns:
            return TEXT.cell_number
        if label_column and column == 0:
            return TEXT.cell_label
        return TEXT.cell

    header = [paragraph(text, TEXT.cell_header) for text in rows[0]]
    body = [
        [paragraph(str(text), cell_style(column)) for column, text in enumerate(row)]
        for row in rows[1:]
    ]
    table = Table([header, *body], colWidths=column_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), color(DARK)),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, color(LIGHT_STONE)]),
                ("LINEBELOW", (0, -1), (-1, -1), 1.0, color(SAND)),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                *_padding(6, 6, 4, 4.5),
            ]
        )
    )
    return table


# ---------------------------------------------------------------- page decoration


def _draw_network_motif(canvas) -> None:
    """Draw a small 4 x 3 grid of connected nodes in the top-right corner of the header."""
    spacing = 1.15 * cm
    nodes = [
        (PAGE_WIDTH - 5.2 * cm + column * spacing, PAGE_HEIGHT - 1.6 * cm - row * spacing)
        for row in range(3)
        for column in range(4)
    ]
    canvas.setStrokeColor(color(TEAL))
    canvas.setLineWidth(1.1)
    for index, (x, y) in enumerate(nodes):
        if index % 4 < 3:  # edge to the right neighbour
            canvas.line(x, y, *nodes[index + 1])
        if index + 4 < len(nodes):  # edge to the neighbour below
            canvas.line(x, y, *nodes[index + 4])
    for index, (x, y) in enumerate(nodes):
        canvas.setFillColor(color(SAND if index == 5 else LIGHT_TEAL))
        canvas.circle(x, y, 0.13 * cm, stroke=0, fill=1)


def draw_header(
    canvas, label: str, title_lines: list[str], subtitle: str, right_text: str = ""
) -> None:
    """Draw the first-page header band.

    Args:
        canvas: the reportlab canvas of the page.
        label: small text above the title (shown in capitals).
        title_lines: one or two lines of title.
        subtitle: one line below the title.
        right_text: optional text at the right end of the subtitle line (author, date).
    """
    canvas.saveState()
    canvas.setFillColor(color(DARK))
    canvas.rect(0, PAGE_HEIGHT - HEADER_HEIGHT, PAGE_WIDTH, HEADER_HEIGHT, stroke=0, fill=1)
    canvas.setFillColor(color(TEAL))
    canvas.rect(0, PAGE_HEIGHT - HEADER_HEIGHT, PAGE_WIDTH, 0.18 * cm, stroke=0, fill=1)
    canvas.setFillColor(color(SAND))
    canvas.rect(
        0, PAGE_HEIGHT - HEADER_HEIGHT - 0.08 * cm, PAGE_WIDTH / 3, 0.08 * cm, stroke=0, fill=1
    )
    _draw_network_motif(canvas)

    canvas.setFillColor(color(SAND))
    canvas.setFont(FONTS["sans_demi"], 8.5)
    canvas.drawString(MARGIN, PAGE_HEIGHT - 1.75 * cm, label.upper())

    canvas.setFillColor(colors.white)
    canvas.setFont(FONTS["sans_bold"], 27)
    for line_number, line in enumerate(title_lines[:2]):
        canvas.drawString(MARGIN, PAGE_HEIGHT - (3.05 + 1.05 * line_number) * cm, line)

    subtitle_y = PAGE_HEIGHT - 5.05 * cm
    canvas.setFillColor(color(STONE))
    canvas.setFont(FONTS["sans"], 10.5)
    canvas.drawString(MARGIN, subtitle_y, subtitle)
    if right_text:
        canvas.setFillColor(color(SAND))
        canvas.setFont(FONTS["sans_medium"], 9)
        canvas.drawRightString(PAGE_WIDTH - MARGIN, subtitle_y, right_text)
    canvas.restoreState()


def draw_top_strip(canvas) -> None:
    """Draw the thin dark strip at the top of every page after the first."""
    canvas.saveState()
    canvas.setFillColor(color(DARK))
    canvas.rect(0, PAGE_HEIGHT - 0.35 * cm, PAGE_WIDTH, 0.35 * cm, stroke=0, fill=1)
    canvas.restoreState()


def draw_footer(canvas, document, text: str) -> None:
    """Draw the footer: a sand rule, `text` on the left, the page number on the right."""
    canvas.saveState()
    baseline = 1.05 * cm
    canvas.setStrokeColor(color(SAND))
    canvas.setLineWidth(0.6)
    canvas.line(MARGIN, baseline + 0.35 * cm, PAGE_WIDTH - MARGIN, baseline + 0.35 * cm)
    canvas.setFillColor(color(MUTED))
    canvas.setFont(FONTS["sans"], 7.5)
    canvas.drawString(MARGIN, baseline, text)
    canvas.setFillColor(color(TEAL))
    canvas.setFont(FONTS["sans_demi"], 7.5)
    canvas.drawRightString(PAGE_WIDTH - MARGIN, baseline, str(document.page))
    canvas.restoreState()


def header_spacer() -> Spacer:
    """Return the space that keeps first-page text below the header band."""
    return Spacer(1, HEADER_HEIGHT - MARGIN + 0.5 * cm)


# ---------------------------------------------------------------- charts


def use_chart_style():
    """Apply the project palette and fonts to seaborn and matplotlib.

    Returns:
        The matplotlib.pyplot module, ready to use.
    """
    os.environ.setdefault("MPLBACKEND", "Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns

    sns.set_theme(
        style="whitegrid",
        context="paper",
        font_scale=1.05,
        rc={
            "font.family": ["Avenir Next", "DejaVu Sans"],
            "axes.edgecolor": STONE,
            "axes.labelcolor": DARK,
            "axes.titlecolor": DARK,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.titlesize": 10.5,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "xtick.color": DARK,
            "ytick.color": DARK,
            "text.color": DARK,
            "grid.color": LIGHT_STONE,
            "grid.linewidth": 0.8,
            "savefig.dpi": 220,
            "savefig.bbox": "tight",
            "savefig.transparent": True,
        },
    )
    sns.set_palette([TEAL, COPPER, LIGHT_TEAL, SAND, DARK, STONE])
    return plt


def format_seconds(seconds: float) -> str:
    """Return a readable duration, such as "2.5 µs", "4.07 ms" or "1.2 s"."""
    if seconds >= 1:
        return f"{seconds:.3g} s"
    if seconds >= 1e-3:
        return f"{seconds * 1e3:.3g} ms"
    if seconds >= 1e-6:
        return f"{seconds * 1e6:.3g} µs"
    return f"{seconds * 1e9:.3g} ns"
