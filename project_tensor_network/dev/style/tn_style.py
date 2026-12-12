"""Shared visual style for every document the project generates (overview, profiling reports, plots).

- Palette: pypalettes "X33": dark teal, teal, light teal, stone, sand, copper.
- Type: Avenir Next for headings, labels and charts; Charter for body text. Both ship with macOS;
  elsewhere the PDF falls back to Helvetica / Times and charts to DejaVu Sans.
- Building blocks: header band, footer, section heading, stat tiles, callout, data table.

Import from any script with:
    sys.path.insert(0, str(<project>/dev/style)); import tn_style as S
"""
from pathlib import Path

from pypalettes import load_cmap
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

# ---------------------------------------------------------------- palette
DARK, TEAL, LTEAL, STONE, SAND, COPPER = (c[:7] for c in load_cmap("X33").colors)
STONE_LIGHT = "#EEF0E8"  # STONE mixed with white: zebra rows, tiles, callouts
INK = "#1E2B30"          # body text
MUTED = "#5A6A70"        # captions, footer


def C(hex_):
    return colors.HexColor(hex_)


# ---------------------------------------------------------------- fonts
AVENIR = "/System/Library/Fonts/Avenir Next.ttc"
CHARTER = "/System/Library/Fonts/Supplemental/Charter.ttc"


def _register_fonts():
    try:
        for name, path, index in [("Sans", AVENIR, 7), ("Sans-Medium", AVENIR, 5), ("Sans-Demi", AVENIR, 2),
                                  ("Sans-Bold", AVENIR, 0), ("Serif", CHARTER, 0), ("Serif-Italic", CHARTER, 1),
                                  ("Serif-Bold", CHARTER, 3), ("Serif-BoldItalic", CHARTER, 2)]:
            pdfmetrics.registerFont(TTFont(name, path, subfontIndex=index))
        pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="Serif-Bold",
                                      italic="Serif-Italic", boldItalic="Serif-BoldItalic")
        pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Demi", italic="Sans", boldItalic="Sans-Demi")
        return {"sans": "Sans", "sans_med": "Sans-Medium", "sans_demi": "Sans-Demi",
                "sans_bold": "Sans-Bold", "serif": "Serif"}
    except Exception:
        return {"sans": "Helvetica", "sans_med": "Helvetica", "sans_demi": "Helvetica-Bold",
                "sans_bold": "Helvetica-Bold", "serif": "Times-Roman"}


F = _register_fonts()

# ---------------------------------------------------------------- page geometry
PAGE_W, PAGE_H = A4
MARGIN = 2.0 * cm
TEXT_W = PAGE_W - 2 * MARGIN
BAND_H = 6.2 * cm

# ---------------------------------------------------------------- paragraph styles
body = ParagraphStyle("body", fontName=F["serif"], fontSize=10.2, leading=14.6, textColor=C(INK),
                      spaceAfter=6, alignment=TA_LEFT)
lead = ParagraphStyle("lead", parent=body, fontSize=12.2, leading=17.5, textColor=C(DARK), spaceAfter=10)
intro = ParagraphStyle("intro", parent=body, keepWithNext=1)
h2 = ParagraphStyle("h2", fontName=F["sans_demi"], fontSize=13.5, leading=17, textColor=C(DARK),
                    spaceBefore=12, spaceAfter=1, keepWithNext=1)
kicker = ParagraphStyle("kicker", fontName=F["sans_demi"], fontSize=7.6, leading=10, textColor=C(COPPER),
                        spaceBefore=12, spaceAfter=0, keepWithNext=1)
bullet = ParagraphStyle("bullet", parent=body, leftIndent=13, bulletIndent=0, spaceAfter=3.5,
                        bulletFontName=F["sans_bold"], bulletColor=C(TEAL))
cell = ParagraphStyle("cell", fontName=F["serif"], fontSize=8.9, leading=11.6, textColor=C(INK))
cell_num = ParagraphStyle("celln", fontName=F["sans"], fontSize=8.6, leading=11.6, textColor=C(INK), alignment=2)
cell_head = ParagraphStyle("cellh", fontName=F["sans_demi"], fontSize=8.2, leading=10.5, textColor=colors.white)
cell_key = ParagraphStyle("cellk", parent=cell, fontName=F["sans_med"], textColor=C(DARK))
caption = ParagraphStyle("cap", fontName=F["sans"], fontSize=8, leading=10.5, textColor=C(MUTED),
                         spaceBefore=3, spaceAfter=4)
stat_num = ParagraphStyle("statn", fontName=F["sans_bold"], fontSize=21, leading=24, textColor=C(TEAL))
stat_txt = ParagraphStyle("statt", fontName=F["sans"], fontSize=8.4, leading=11, textColor=C(DARK))
callout_style = ParagraphStyle("callout", parent=body, fontSize=10.4, leading=15, textColor=C(DARK), spaceAfter=0)


def P(text, style=body):
    return Paragraph(text, style)


def bullets(*items):
    return [Paragraph(t, bullet, bulletText="•") for t in items]


# ---------------------------------------------------------------- building blocks
def section(label, title):
    """Small copper kicker above a dark heading, then a short sand rule; kept with what follows."""
    rule = Table([[""]], colWidths=[1.6 * cm], rowHeights=[2.2])
    rule.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), C(SAND)), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    rule.hAlign = "LEFT"
    rule.keepWithNext = 1
    gap = Spacer(1, 6)
    gap.keepWithNext = 1
    return [P(label.upper(), kicker), P(title, h2), rule, gap]


def callout(text, accent=COPPER):
    t = Table([[P(text, callout_style)]], colWidths=[TEXT_W])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C(STONE_LIGHT)), ("LINEBEFORE", (0, 0), (0, -1), 3.2, C(accent)),
        ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))
    return t


def stat_tiles(items):
    """A row of up to three tiles: (big number, explanation)."""
    gap = 0.35 * cm
    n = len(items)
    w = (TEXT_W - (n - 1) * gap) / n
    row, widths = [], []
    for k, (number, text) in enumerate(items):
        inner = Table([[P(number, stat_num)], [P(text, stat_txt)]], colWidths=[w - 0.5 * cm])
        inner.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                   ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        row.append(inner); widths.append(w)
        if k < n - 1:
            row.append(""); widths.append(gap)
    t = Table([row], colWidths=widths)
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
             ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 6)]
    for col in range(0, len(row), 2):
        style += [("BACKGROUND", (col, 0), (col, 0), C(STONE_LIGHT)), ("LINEABOVE", (col, 0), (col, 0), 2.4, C(TEAL))]
    t.setStyle(TableStyle(style))
    return t


def data_table(rows, widths, key_col=True, numeric_cols=()):
    """Dark header row, zebra body rows; first column in the label face, numeric columns right-aligned."""
    data = [[P(c, cell_head) for c in rows[0]]]
    for r in rows[1:]:
        data.append([P(str(c), cell_num if i in numeric_cols else cell_key if (key_col and i == 0) else cell)
                     for i, c in enumerate(r)])
    t = Table(data, colWidths=widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), C(DARK)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, C(STONE_LIGHT)]),
        ("LINEBELOW", (0, -1), (-1, -1), 1.0, C(SAND)), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
    ]
    t.setStyle(TableStyle(style))
    return t


# ---------------------------------------------------------------- page decoration
def draw_header_band(canvas, label, title_lines, subtitle, right_text=""):
    """First-page band: copper-sand label, white title (1-2 lines), stone subtitle, network motif."""
    canvas.saveState()
    canvas.setFillColor(C(DARK)); canvas.rect(0, PAGE_H - BAND_H, PAGE_W, BAND_H, stroke=0, fill=1)
    canvas.setFillColor(C(TEAL)); canvas.rect(0, PAGE_H - BAND_H, PAGE_W, 0.18 * cm, stroke=0, fill=1)
    canvas.setFillColor(C(SAND)); canvas.rect(0, PAGE_H - BAND_H - 0.08 * cm, PAGE_W * 0.33, 0.08 * cm, stroke=0, fill=1)
    canvas.setStrokeColor(C(TEAL)); canvas.setLineWidth(1.1)
    pts = [(PAGE_W - 5.2 * cm + dx * 1.15 * cm, PAGE_H - 1.6 * cm - dy * 1.15 * cm) for dy in range(3) for dx in range(4)]
    for k, (x, y) in enumerate(pts):
        if k % 4 < 3: canvas.line(x, y, *pts[k + 1])
        if k + 4 < len(pts): canvas.line(x, y, *pts[k + 4])
    for k, (x, y) in enumerate(pts):
        canvas.setFillColor(C(SAND) if k == 5 else C(LTEAL)); canvas.circle(x, y, 0.13 * cm, stroke=0, fill=1)
    x = MARGIN
    canvas.setFillColor(C(SAND)); canvas.setFont(F["sans_demi"], 8.5)
    canvas.drawString(x, PAGE_H - 1.75 * cm, label.upper())
    canvas.setFillColor(colors.white); canvas.setFont(F["sans_bold"], 27)
    for i, line in enumerate(title_lines[:2]):
        canvas.drawString(x, PAGE_H - (3.05 + 1.05 * i) * cm, line)
    canvas.setFillColor(C(STONE)); canvas.setFont(F["sans"], 10.5)
    canvas.drawString(x, PAGE_H - 5.05 * cm, subtitle)
    if right_text:
        canvas.setFont(F["sans_med"], 9); canvas.setFillColor(C(SAND))
        canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 5.05 * cm, right_text)
    canvas.restoreState()


def draw_top_strip(canvas):
    canvas.saveState()
    canvas.setFillColor(C(DARK)); canvas.rect(0, PAGE_H - 0.35 * cm, PAGE_W, 0.35 * cm, stroke=0, fill=1)
    canvas.restoreState()


def draw_footer(canvas, doc, text):
    canvas.saveState()
    y = 1.05 * cm
    canvas.setStrokeColor(C(SAND)); canvas.setLineWidth(0.6)
    canvas.line(MARGIN, y + 0.35 * cm, PAGE_W - MARGIN, y + 0.35 * cm)
    canvas.setFont(F["sans"], 7.5); canvas.setFillColor(C(MUTED)); canvas.drawString(MARGIN, y, text)
    canvas.setFillColor(C(TEAL)); canvas.setFont(F["sans_demi"], 7.5)
    canvas.drawRightString(PAGE_W - MARGIN, y, f"{doc.page}")
    canvas.restoreState()


def band_spacer():
    """Space at the top of the first page's story so text starts below the header band."""
    return Spacer(1, BAND_H - MARGIN + 0.5 * cm)


# ---------------------------------------------------------------- charts
def use_chart_style():
    """Seaborn/matplotlib theme in the project palette and fonts. Returns pyplot."""
    import os
    os.environ.setdefault("MPLBACKEND", "Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns

    sns.set_theme(style="whitegrid", context="paper", font_scale=1.05, rc={
        "font.family": ["Avenir Next", "DejaVu Sans"],
        "axes.edgecolor": STONE, "axes.labelcolor": DARK, "axes.titlecolor": DARK,
        "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlesize": 10.5,
        "xtick.color": DARK, "ytick.color": DARK, "text.color": DARK,
        "grid.color": STONE_LIGHT, "grid.linewidth": 0.8,
        "axes.spines.top": False, "axes.spines.right": False,
        "savefig.dpi": 220, "savefig.bbox": "tight", "savefig.transparent": True,
    })
    sns.set_palette([TEAL, COPPER, LTEAL, SAND, DARK, STONE])
    return plt


def fmt_seconds(s: float) -> str:
    """Human-readable duration: 2.5 µs, 4.07 ms, 1.2 s."""
    if s >= 1:
        return f"{s:.3g} s"
    if s >= 1e-3:
        return f"{s * 1e3:.3g} ms"
    if s >= 1e-6:
        return f"{s * 1e6:.3g} µs"
    return f"{s * 1e9:.3g} ns"


STYLE_DIR = Path(__file__).resolve().parent
