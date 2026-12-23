"""Markdown (headings, paragraphs, lists, tables, bold) -> PDF."""
import re
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, Spacer

F = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("R", F + "DejaVuSans.ttf")); pdfmetrics.registerFont(TTFont("B", F + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFontFamily("R", normal="R", bold="B", italic="R", boldItalic="B")
body = ParagraphStyle("b", fontName="R", fontSize=9.2, leading=12.5, spaceAfter=4)
cell = ParagraphStyle("c", parent=body, fontSize=7.8, leading=10, spaceAfter=0)
h1 = ParagraphStyle("h1", parent=body, fontName="B", fontSize=14, leading=18)
h2 = ParagraphStyle("h2", parent=body, fontName="B", fontSize=11, leading=14, spaceBefore=6)

def fmt(t):
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t.replace("&", "&amp;").replace("<", "&lt;"))

def convert(src):
    flow, rows = [], []
    for line in src.read_text().splitlines() + [""]:
        if line.startswith("|"):
            if not set(line) <= set("|-"):
                rows.append([Paragraph(fmt(c.strip()), cell) for c in line.strip("|").split("|")])
            continue
        if rows:
            n = len(rows[0]); w = 523
            flow += [Table(rows, colWidths=[w*.34] + [w*.66/(n-1)]*(n-1), repeatRows=1, style=[
                ("GRID", (0, 0), (-1, -1), .4, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e8f0")),
                ("VALIGN", (0, 0), (-1, -1), "TOP")]), Spacer(1, 6)]
            rows = []
        if line.startswith("## "): flow.append(Paragraph(fmt(line[3:]), h2))
        elif line.startswith("# "): flow.append(Paragraph(fmt(line[2:]), h1))
        elif line.startswith("- "): flow.append(Paragraph(fmt(line[2:]), body, bulletText="•"))
        elif line: flow.append(Paragraph(fmt(line), body))
    SimpleDocTemplate(str(src.with_suffix(".pdf")), pagesize=A4, leftMargin=36, rightMargin=36, topMargin=32, bottomMargin=32).build(flow)

for name in ["CFO_MEMO.md", "REPORT.md"]:
    convert(Path(__file__).parent / name)
