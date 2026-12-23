"""Build the polished DOCX report from the checked-in analysis and SQL."""

from __future__ import annotations

import re
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
SOURCE_REPORT = REPORTS / "analysis_report.md"
SOURCE_SQL = ROOT / "sql" / "answers.sql"
OUTPUT = REPORTS / "Zippto_Night_Owl_Analysis_Report.docx"

NAVY = "10233F"
INK = "1D2D40"
TEAL = "0B9B91"
MINT = "E6F5F2"
CORAL = "E76F51"
PALE_CORAL = "FCEBE6"
GOLD = "F4B942"
PALE_GOLD = "FFF5DB"
PALE_BLUE = "EDF3FA"
MID = "5D6B7A"
WHITE = "FFFFFF"
GRID = "D8E0E8"

WEEKLY_LIFT = [
    (0.0290, 0.0222, 0.0358),
    (0.0214, 0.0149, 0.0280),
    (0.0103, 0.0037, 0.0169),
    (0.0114, 0.0051, 0.0177),
    (0.0082, 0.0019, 0.0145),
    (0.0102, 0.0038, 0.0166),
    (0.0061, -0.0003, 0.0125),
    (0.0000, -0.0063, 0.0063),
]

FORECAST = [
    (3441.0, 3344.0, 3538.0, 3281.3, 3600.7),
    (3392.9, 3280.2, 3505.6, 3223.9, 3562.0),
    (3345.5, 3217.1, 3473.9, 3166.3, 3524.7),
    (3298.8, 3154.9, 3442.6, 3108.7, 3488.8),
]


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default()


def draw_wrapped(
    draw: ImageDraw.ImageDraw,
    text: str,
    box: tuple[int, int, int, int],
    typeface: ImageFont.ImageFont,
    fill: tuple[int, int, int],
    line_gap: int = 7,
) -> None:
    x1, y1, x2, y2 = box
    max_width = x2 - x1
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=typeface)[2] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    line_height = draw.textbbox((0, 0), "Ag", font=typeface)[3] + line_gap
    total_height = len(lines) * line_height
    y = y1 + max(0, (y2 - y1 - total_height) // 2)
    for line in lines:
        draw.text((x1, y), line, font=typeface, fill=fill)
        y += line_height


def draw_arrow(draw: ImageDraw.ImageDraw, x1: int, x2: int, y: int, color: tuple[int, int, int]) -> None:
    draw.line((x1, y, x2 - 12, y), fill=color, width=6)
    draw.polygon([(x2 - 13, y - 10), (x2, y), (x2 - 13, y + 10)], fill=color)


def make_pipeline_image(path: Path) -> None:
    image = Image.new("RGB", (1700, 440), "#F5F8FC")
    draw = ImageDraw.Draw(image)
    draw.text((48, 28), "FROM RAW ORDERS TO A CFO DECISION", font=font(28, True), fill="#10233F")
    labels = [
        ("RAW EVIDENCE", "340,249 source rows\n16 weeks · 4 cities\norders, users, stores, riders"),
        ("CLEAN & RECONCILE", "deduplicate IDs\nnormalize cities and time\nlink refunds; remove tests"),
        ("MEASURE", "316,981 delivered\n173,726 launch orders\n42,000 assigned users"),
        ("TEST & COST", "fully loaded unit economics\nintention-to-treat experiment\nshort-horizon forecast"),
        ("DECIDE", "no blanket night offer\nfocus by city and hour\nrun a targeted follow-up"),
    ]
    colors = ["#EDF3FA", "#E6F5F2", "#E7F1FB", "#FFF5DB", "#FCEBE6"]
    x_positions = [42, 379, 716, 1053, 1390]
    for index, (title, body) in enumerate(labels):
        x = x_positions[index]
        draw.rounded_rectangle((x, 110, x + 267, 364), radius=20, fill=colors[index], outline="#D5DFE9", width=2)
        draw.text((x + 20, 132), title, font=font(21, True), fill="#10233F")
        draw_wrapped(draw, body.replace("\n", "   "), (x + 18, 176, x + 249, 335), font(18), (44, 60, 79), 11)
        if index < len(labels) - 1:
            draw_arrow(draw, x + 273, x_positions[index + 1] - 8, 238, (11, 155, 145))
    image.save(path)


def make_margin_image(path: Path) -> None:
    width, height = 1450, 500
    image = Image.new("RGB", (width, height), "#FFFFFF")
    draw = ImageDraw.Draw(image)
    draw.text((64, 34), "THE NIGHT FIXED-COST LOAD CHANGES THE ANSWER", font=font(26, True), fill="#10233F")
    draw.text((65, 78), "Fully loaded contribution per delivered order (₹)", font=font(18), fill="#5D6B7A")
    chart_left, chart_right = 395, 1330
    axis_min, axis_max = -50, 110
    scale = (chart_right - chart_left) / (axis_max - axis_min)
    zero_x = chart_left + int((0 - axis_min) * scale)
    for tick in [-50, 0, 50, 100]:
        x = chart_left + int((tick - axis_min) * scale)
        draw.line((x, 145, x, 414), fill="#E4EAF0", width=2)
        draw.text((x - 18, 420), str(tick), font=font(16), fill="#5D6B7A")
    draw.line((zero_x, 136, zero_x, 411), fill="#10233F", width=3)
    rows = [
        ("Day", 94.88, "#0B9B91", 190),
        ("Night", -24.36, "#E76F51", 300),
    ]
    for label, value, color, y in rows:
        draw.text((72, y + 10), label, font=font(22, True), fill="#1D2D40")
        end_x = zero_x + int(value * scale)
        bar_left = min(zero_x, end_x)
        bar_right = max(zero_x, end_x)
        draw.rounded_rectangle((bar_left, y, bar_right, y + 52), radius=10, fill=color)
        value_text = f"{value:+.2f}"
        value_x = end_x + 16 if value >= 0 else end_x - 112
        draw.text((value_x, y + 12), value_text, font=font(21, True), fill=color)
    draw.text((72, 462), "Night-store overhead: ₹2,060,800 across all 896 enabled store-nights, including zero-order nights.",
              font=font(16), fill="#5D6B7A")
    image.save(path)


def make_experiment_image(path: Path) -> None:
    width, height = 1450, 610
    image = Image.new("RGB", (width, height), "#FFFFFF")
    draw = ImageDraw.Draw(image)
    draw.text((62, 30), "NIGHT-FREQUENCY LIFT FADES BY WEEK 8", font=font(26, True), fill="#10233F")
    draw.text((63, 72), "Free delivery minus control · night orders per assigned user · weekly 95% CIs",
              font=font(17), fill="#5D6B7A")
    left, top, right, bottom = 135, 135, 1370, 490
    min_y, max_y = -0.01, 0.04

    def y_pos(value: float) -> int:
        return bottom - int((value - min_y) / (max_y - min_y) * (bottom - top))

    for tick in [-0.01, 0, 0.01, 0.02, 0.03, 0.04]:
        y = y_pos(tick)
        draw.line((left, y, right, y), fill="#E6EBF0", width=2)
        draw.text((48, y - 12), f"{tick:.2f}", font=font(15), fill="#5D6B7A")
    zero_y = y_pos(0)
    draw.line((left, zero_y, right, zero_y), fill="#10233F", width=3)
    points = []
    step = (right - left) / 7
    for i, (mean, low, high) in enumerate(WEEKLY_LIFT):
        x = int(left + i * step)
        draw.line((x, y_pos(low), x, y_pos(high)), fill="#0B9B91", width=5)
        draw.line((x - 10, y_pos(low), x + 10, y_pos(low)), fill="#0B9B91", width=4)
        draw.line((x - 10, y_pos(high), x + 10, y_pos(high)), fill="#0B9B91", width=4)
        points.append((x, y_pos(mean)))
        draw.ellipse((x - 8, y_pos(mean) - 8, x + 8, y_pos(mean) + 8), fill="#0B9B91", outline="#FFFFFF", width=2)
        draw.text((x - 10, bottom + 18), str(i + 1), font=font(16, True), fill="#1D2D40")
    draw.line(points, fill="#0B9B91", width=4)
    draw.text((left, bottom + 54), "Launch week", font=font(16), fill="#5D6B7A")
    draw.rounded_rectangle((830, 526, 1370, 577), radius=12, fill="#FFF5DB")
    draw.text((850, 541), "Week 8: −0.0000 · 95% CI [−0.0063, +0.0063]", font=font(16, True), fill="#735516")
    image.save(path)


def make_forecast_image(path: Path) -> None:
    width, height = 1450, 560
    image = Image.new("RGB", (width, height), "#FFFFFF")
    draw = ImageDraw.Draw(image)
    draw.text((62, 30), "FOUR-WEEK NIGHT-DEMAND BASELINE", font=font(26, True), fill="#10233F")
    draw.text((63, 72), "All cities combined · expected weekly orders and 95% prediction interval",
              font=font(17), fill="#5D6B7A")
    left, top, right, bottom = 150, 135, 1360, 435
    min_y, max_y = 3000, 3700

    def y_pos(value: float) -> int:
        return bottom - int((value - min_y) / (max_y - min_y) * (bottom - top))

    for tick in range(3000, 3701, 100):
        y = y_pos(tick)
        draw.line((left, y, right, y), fill="#E6EBF0", width=2)
        draw.text((65, y - 11), f"{tick:,}", font=font(15), fill="#5D6B7A")
    xs = [left + int(i * (right - left) / 3) for i in range(4)]
    upper = [(x, y_pos(row[4])) for x, row in zip(xs, FORECAST)]
    lower = [(x, y_pos(row[3])) for x, row in zip(xs, FORECAST)]
    draw.polygon(upper + list(reversed(lower)), fill="#E6F5F2")
    mean_points = [(x, y_pos(row[0])) for x, row in zip(xs, FORECAST)]
    draw.line(mean_points, fill="#0B9B91", width=5)
    for index, (x, row) in enumerate(zip(xs, FORECAST)):
        y = y_pos(row[0])
        draw.ellipse((x - 9, y - 9, x + 9, y + 9), fill="#0B9B91", outline="#FFFFFF", width=2)
        draw.text((x - 25, bottom + 18), f"W{index + 1}", font=font(16, True), fill="#1D2D40")
        draw.text((x - 37, y - 33), f"{row[0]:,.0f}", font=font(15, True), fill="#08766F")
    draw.text((150, 488), "Shaded band = prediction interval; it includes daily count variation, not only parameter uncertainty.",
              font=font(15), fill="#5D6B7A")
    image.save(path)


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top: int = 90, start: int = 105, bottom: int = 90, end: int = 105) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{margin}"))
        if node is None:
            node = OxmlElement(f"w:{margin}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    tr_pr.append(repeat)


def add_page_number(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instruction, separate, text, end])


def add_hyperlink(paragraph, text: str, url: str) -> None:
    relationship_id = paragraph.part.relate_to(
        url,
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True,
    )
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), relationship_id)
    run = OxmlElement("w:r")
    properties = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), TEAL)
    properties.append(color)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    properties.append(underline)
    run.append(properties)
    text_node = OxmlElement("w:t")
    text_node.text = text
    run.append(text_node)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def markdown_url(url: str) -> str | None:
    if url.startswith("http://") or url.startswith("https://"):
        return url
    if url.startswith("#"):
        return None
    relative = (Path("reports") / url).as_posix()
    normalized = str(Path(relative)).replace("\\", "/")
    parts: list[str] = []
    for part in normalized.split("/"):
        if part == "..":
            if parts:
                parts.pop()
        elif part != ".":
            parts.append(part)
    return "https://github.com/dhruvjoshi07/ZipptoNightOwl/blob/main/" + "/".join(parts)


INLINE_PATTERN = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\)|\*[^*]+\*)")


def add_inline(paragraph, text: str, base_size: float = 9.5) -> None:
    position = 0
    for match in INLINE_PATTERN.finditer(text):
        if match.start() > position:
            run = paragraph.add_run(text[position:match.start()])
            run.font.size = Pt(base_size)
            run.font.color.rgb = RGBColor.from_string(INK)
        token = match.group(0)
        if token.startswith("**"):
            run = paragraph.add_run(token[2:-2])
            run.bold = True
            run.font.color.rgb = RGBColor.from_string(NAVY)
        elif token.startswith("`"):
            run = paragraph.add_run(token[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt(base_size - 0.3)
            run.font.color.rgb = RGBColor.from_string(TEAL)
        elif token.startswith("["):
            link_match = re.fullmatch(r"\[([^\]]+)\]\(([^)]+)\)", token)
            if link_match:
                target = markdown_url(link_match.group(2))
                if target:
                    add_hyperlink(paragraph, link_match.group(1), target)
                else:
                    paragraph.add_run(link_match.group(1))
        else:
            run = paragraph.add_run(token[1:-1])
            run.italic = True
            run.font.color.rgb = RGBColor.from_string(INK)
        position = match.end()
    if position < len(text):
        run = paragraph.add_run(text[position:])
        run.font.size = Pt(base_size)
        run.font.color.rgb = RGBColor.from_string(INK)


def parse_table_row(line: str) -> list[str]:
    content = line.strip().strip("|")
    return [cell.strip() for cell in content.split("|")]


def is_table_separator(line: str) -> bool:
    cells = parse_table_row(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells)


def add_markdown_table(document: Document, rows: list[list[str]], wide: bool = False) -> None:
    if len(rows) < 2:
        return
    table = document.add_table(rows=1, cols=len(rows[0]))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.style = "Table Grid"
    page_width = 9.7 if wide else 6.95
    col_width = page_width / len(rows[0])
    header = table.rows[0]
    set_repeat_table_header(header)
    for col_index, value in enumerate(rows[0]):
        cell = header.cells[col_index]
        cell.width = Inches(col_width)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_shading(cell, NAVY)
        set_cell_margins(cell, top=115, bottom=115)
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        add_inline(paragraph, value, 7.7 if len(rows[0]) > 6 else 8.1)
        for run in paragraph.runs:
            run.bold = True
            run.font.color.rgb = RGBColor.from_string(WHITE)
            run.font.size = Pt(7.7 if len(rows[0]) > 6 else 8.1)
    for row_index, values in enumerate(rows[1:]):
        row = table.add_row()
        for col_index, value in enumerate(values):
            cell = row.cells[col_index]
            cell.width = Inches(col_width)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            fill = WHITE if row_index % 2 == 0 else "F5F8FC"
            if "Margin / order" in rows[0][col_index] and value.strip().startswith("-"):
                fill = PALE_CORAL
            elif "Margin / order" in rows[0][col_index] and value.strip().startswith("₹"):
                fill = MINT
            set_cell_shading(cell, fill)
            paragraph = cell.paragraphs[0]
            paragraph.alignment = (
                WD_ALIGN_PARAGRAPH.LEFT if col_index < 2 and len(rows[0]) > 3
                else WD_ALIGN_PARAGRAPH.RIGHT if len(rows[0]) > 3
                else WD_ALIGN_PARAGRAPH.LEFT
            )
            add_inline(paragraph, value, 7.1 if len(rows[0]) > 6 else 8.0)
            for run in paragraph.runs:
                run.font.size = Pt(7.1 if len(rows[0]) > 6 else 8.0)
                run.font.color.rgb = RGBColor.from_string(INK)
    document.add_paragraph().paragraph_format.space_after = Pt(0)


def add_code_block(document: Document, text: str) -> None:
    for line in text.splitlines():
        paragraph = document.add_paragraph()
        paragraph.paragraph_format.left_indent = Inches(0.12)
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.line_spacing = 1.0
        run = paragraph.add_run(line or " ")
        run.font.name = "Consolas"
        run.font.size = Pt(7.3)
        run.font.color.rgb = RGBColor.from_string("26384D")


def add_picture(document: Document, path: Path, caption: str, width: float = 6.85) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(5)
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.add_run().add_picture(str(path), width=Inches(width))
    caption_paragraph = document.add_paragraph()
    caption_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption_paragraph.paragraph_format.space_after = Pt(10)
    run = caption_paragraph.add_run(caption)
    run.italic = True
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor.from_string(MID)


def set_heading_styles(document: Document) -> None:
    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Aptos"
    normal.font.size = Pt(9.5)
    normal.font.color.rgb = RGBColor.from_string(INK)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.08
    for style_name, size, color in [
        ("Title", 34, NAVY),
        ("Heading 1", 25, NAVY),
        ("Heading 2", 18, TEAL),
        ("Heading 3", 12.5, NAVY),
    ]:
        style = styles[style_name]
        style.font.name = "Aptos Display"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(15)
        style.paragraph_format.space_after = Pt(7)
        style.paragraph_format.keep_with_next = True


def add_header_footer(document: Document) -> None:
    for section in document.sections:
        section.header_distance = Inches(0.28)
        section.footer_distance = Inches(0.3)
        header = section.header.paragraphs[0]
        header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        run = header.add_run("ZIPPTO  /  NIGHT OWL   •   DECISION REPORT")
        run.font.name = "Aptos"
        run.font.size = Pt(7.5)
        run.font.bold = True
        run.font.color.rgb = RGBColor.from_string(TEAL)
        footer = section.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        footer.add_run("Zippto Night Owl  |  23 Dec 2026  |  ").font.size = Pt(8)
        add_page_number(footer)


def add_cover(document: Document) -> None:
    section = document.sections[0]
    section.page_width = Inches(8.27)
    section.page_height = Inches(11.69)
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.66)
    section.right_margin = Inches(0.66)

    spacer = document.add_paragraph()
    spacer.paragraph_format.space_before = Pt(58)
    spacer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    eyebrow = spacer.add_run("DATA ANALYST  •  GEN AI  •  ROUND 2")
    eyebrow.bold = True
    eyebrow.font.size = Pt(10)
    eyebrow.font.color.rgb = RGBColor.from_string(TEAL)

    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(12)
    title.paragraph_format.space_after = Pt(2)
    run = title.add_run("ZIPPTO\nNIGHT OWL")
    run.bold = True
    run.font.name = "Aptos Display"
    run.font.size = Pt(39)
    run.font.color.rgb = RGBColor.from_string(NAVY)

    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_after = Pt(18)
    run = subtitle.add_run("Are 00:00–04:00 grocery orders building a habit—or burning cash?")
    run.font.size = Pt(15)
    run.font.color.rgb = RGBColor.from_string(MID)

    decision = document.add_table(rows=1, cols=1)
    decision.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = decision.cell(0, 0)
    set_cell_shading(cell, NAVY)
    set_cell_margins(cell, top=240, bottom=240, start=260, end=260)
    paragraph = cell.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("THE CALL: DO NOT ROLL OUT BLANKET FREE DELIVERY OVERNIGHT")
    run.bold = True
    run.font.size = Pt(14)
    run.font.color.rgb = RGBColor.from_string(WHITE)
    detail = cell.add_paragraph()
    detail.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = detail.add_run("Test targeted economics first; night contribution is negative after every enabled store-night is charged.")
    run.font.size = Pt(9.5)
    run.font.color.rgb = RGBColor.from_string("D8EAF0")

    document.add_paragraph()
    kpis = document.add_table(rows=2, cols=2)
    kpis.alignment = WD_TABLE_ALIGNMENT.CENTER
    kpis.autofit = False
    metrics = [
        ("−₹24.36", "Fully loaded night contribution / order", PALE_CORAL, CORAL),
        ("+₹94.88", "Fully loaded day contribution / order", MINT, TEAL),
        ("+14.85%", "Night orders / assigned user lift", PALE_BLUE, NAVY),
        ("p = .341", "Exact 50:50 SRM check", PALE_GOLD, "8A6514"),
    ]
    for index, (value, label, fill, accent) in enumerate(metrics):
        cell = kpis.cell(index // 2, index % 2)
        cell.width = Inches(3.35)
        set_cell_shading(cell, fill)
        set_cell_margins(cell, top=220, bottom=210, start=220, end=220)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(value)
        run.bold = True
        run.font.size = Pt(22)
        run.font.color.rgb = RGBColor.from_string(accent)
        p2 = cell.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p2.add_run(label)
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor.from_string(INK)

    scope = document.add_paragraph()
    scope.alignment = WD_ALIGN_PARAGRAPH.CENTER
    scope.paragraph_format.space_before = Pt(28)
    run = scope.add_run("Analysis window: 28 Sep–22 Nov 2026 IST  |  16 source weeks  |  8 post-launch weeks")
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor.from_string(MID)
    owner = document.add_paragraph()
    owner.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = owner.add_run("Prepared by Dhruv Joshi  •  23 December 2026")
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor.from_string(MID)
    document.add_page_break()


def add_executive_pages(document: Document, pipeline: Path, margin: Path) -> None:
    document.add_heading("Executive decision", level=1)
    paragraph = document.add_paragraph()
    add_inline(
        paragraph,
        "Zippto’s night service is **not yet financially self-sustaining**. The free-delivery offer "
        "increased night-order frequency, but it did not measurably increase the share of users who "
        "ordered, and it reduced variable contribution per assigned user. After fixed night-store "
        "costs—including nights with no orders—night contribution is **−₹24.36 per order**.",
    )
    highlights = [
        ("Economics", "Day orders generate +₹94.88 per order; night orders lose ₹24.36 after shared store overhead."),
        ("Causal offer effect", "Night frequency rose 14.85% per assigned user; conversion was effectively unchanged (+0.04 pp)."),
        ("Profit trade-off", "Free delivery lowered variable contribution by ₹7.75 per assigned user (95% CI −₹13.93 to −₹1.57)."),
        ("Growth claim", "No statistically clear daytime halo; the observed night-user cohort difference is near zero and observational."),
        ("Where to focus", "Hyderabad is weakest at −₹54.67 per night order; Bengaluru is closest to break-even at −₹4.69."),
    ]
    table = document.add_table(rows=0, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    for i, (label, text) in enumerate(highlights):
        cells = table.add_row().cells
        set_cell_shading(cells[0], NAVY if i == 0 else PALE_BLUE)
        set_cell_shading(cells[1], WHITE if i % 2 == 0 else "F5F8FC")
        for cell in cells:
            set_cell_margins(cell, top=125, bottom=125, start=150, end=150)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cells[0].paragraphs[0]
        run = p.add_run(label)
        run.bold = True
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor.from_string(WHITE if i == 0 else NAVY)
        p = cells[1].paragraphs[0]
        add_inline(p, text, 9)

    document.add_heading("What to do next", level=2)
    for title, body in [
        ("Keep the rollout gated", "Do not retain blanket free delivery. Run a pre-registered, city-stratified test of minimum baskets, selective pricing, or capped night hours."),
        ("Treat unit economics as the gate", "Require positive fully loaded contribution, including every enabled store-night, before expanding."),
        ("Protect causal learning", "Track assigned users, actual offer exposure, conversion, frequency, AOV and variable contribution by week; pre-specify the novelty and stopping rules."),
    ]:
        p = document.add_paragraph(style="List Bullet")
        add_inline(p, f"**{title}:** {body}")

    document.add_heading("Study at a glance", level=2)
    paragraph = document.add_paragraph()
    add_inline(
        paragraph,
        "Business question: **Are orders between midnight and 04:00 IST creating incremental customer value, "
        "or are they destroying margin?** The offer was waived for a randomized half of assigned users. "
        "This analysis cleans the 16-week source data, evaluates the eight weeks since launch "
        "(28 Sep–22 Nov 2026), and separates causal offer effects from observational cohort patterns.",
    )
    document.add_page_break()
    document.add_heading("Analysis journey", level=1)
    add_picture(document, pipeline, "Figure 1. The analysis connects the raw-data audit to an explicit CFO decision.")
    document.add_heading("Reading the economics", level=2)
    add_picture(document, margin, "Figure 2. Positive day contribution does not offset negative, fully loaded night contribution.")
    p = document.add_paragraph()
    add_inline(
        p,
        "The distinction matters: night orders contribute **₹45.87/order before fixed store costs**, "
        "but the ₹2,060,800 shared overhead equals **₹70.23 per night order**, taking the final result "
        "to **−₹24.36/order**. A variable-margin-only view would overstate the case for expansion.",
    )
    document.add_page_break()


def add_contents(document: Document) -> None:
    document.add_heading("Contents", level=1)
    sections = [
        ("01", "Decision memo and executive findings"),
        ("02", "Study scope and analysis journey"),
        ("03", "M1 · Data quality and cleaning decisions"),
        ("04", "M2 · Unit economics by city and hour"),
        ("05", "M3 · Twelve business questions and answers"),
        ("06", "M4 · Randomized experiment and novelty"),
        ("07", "M5 · Interactive dashboard"),
        ("08", "Growth bonus · Daytime halo and four-week forecast"),
        ("09", "Margin reconciliation, AI judgment and limitations"),
        ("10", "Appendix · Executable DuckDB SQL"),
    ]
    table = document.add_table(rows=0, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, (number, title) in enumerate(sections):
        cells = table.add_row().cells
        set_cell_shading(cells[0], TEAL)
        set_cell_shading(cells[1], "F5F8FC" if i % 2 == 0 else WHITE)
        for cell in cells:
            set_cell_margins(cell, top=140, bottom=140, start=180, end=180)
        p = cells[0].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(number)
        run.bold = True
        run.font.color.rgb = RGBColor.from_string(WHITE)
        run.font.size = Pt(11)
        p = cells[1].paragraphs[0]
        run = p.add_run(title)
        run.font.size = Pt(11)
        run.font.color.rgb = RGBColor.from_string(NAVY)
    document.add_paragraph()
    p = document.add_paragraph()
    add_inline(p, "**How to use this report:** read the one-page CFO memo first, then use the method and query appendix to reproduce each conclusion.")
    document.add_page_break()


def should_page_break_heading(text: str) -> bool:
    return text.startswith(
        (
            "M1 —",
            "M2 —",
            "M3 —",
            "M4 —",
            "Growth bonus —",
            "M7 —",
            "Limitations",
        )
    )


def parse_markdown_report(document: Document, markdown: str, visuals: dict[str, Path]) -> None:
    lines = markdown.splitlines()
    buffer: list[str] = []
    in_code = False
    code_lines: list[str] = []
    index = 0
    in_wide_section = False

    def flush_paragraph() -> None:
        if buffer:
            paragraph = document.add_paragraph()
            add_inline(paragraph, " ".join(part.strip() for part in buffer), 9.2)
            buffer.clear()

    while index < len(lines):
        raw = lines[index]
        line = raw.strip()
        if line.startswith("```"):
            flush_paragraph()
            if in_code:
                add_code_block(document, "\n".join(code_lines))
                code_lines.clear()
            in_code = not in_code
            index += 1
            continue
        if in_code:
            code_lines.append(raw)
            index += 1
            continue
        if not line:
            flush_paragraph()
            index += 1
            continue

        if line.startswith("# "):
            flush_paragraph()
            index += 1
            continue
        heading_match = re.match(r"^(#{2,3})\s+(.+)$", line)
        if heading_match:
            flush_paragraph()
            level = len(heading_match.group(1)) - 1
            heading = heading_match.group(2).replace("**", "")
            if heading.startswith("Growth bonus —"):
                add_dashboard_companion(document)
            if heading.startswith("CFO memo"):
                while index < len(lines) and not lines[index].strip().startswith("## M1"):
                    index += 1
                continue
            if heading.startswith("Margin reconciliation"):
                section = document.add_section(WD_SECTION.NEW_PAGE)
                section.orientation = WD_ORIENT.LANDSCAPE
                section.page_width = Inches(11.69)
                section.page_height = Inches(8.27)
                section.top_margin = Inches(0.52)
                section.bottom_margin = Inches(0.5)
                section.left_margin = Inches(0.65)
                section.right_margin = Inches(0.65)
                in_wide_section = True
            if heading.startswith("M7 —") and in_wide_section:
                section = document.add_section(WD_SECTION.NEW_PAGE)
                section.orientation = WD_ORIENT.PORTRAIT
                section.page_width = Inches(8.27)
                section.page_height = Inches(11.69)
                section.top_margin = Inches(0.68)
                section.bottom_margin = Inches(0.65)
                section.left_margin = Inches(0.66)
                section.right_margin = Inches(0.66)
                in_wide_section = False
            if level == 1 and should_page_break_heading(heading):
                paragraph = document.add_heading(heading, level=level)
                paragraph.paragraph_format.page_break_before = True
            else:
                document.add_heading(heading, level=level)
            if heading.startswith("M2 —"):
                add_picture(document, visuals["margin"], "Figure 3. Contribution by day and night after fixed night-store costs.")
            if heading.startswith("M4 —"):
                add_picture(document, visuals["experiment"], "Figure 4. The weekly frequency advantage shrinks; week-level estimates are descriptive.")
            if heading.startswith("Four-week baseline night-demand forecast"):
                add_picture(document, visuals["forecast"], "Figure 5. Short-horizon planning baseline; shaded band is the prediction interval.")
            index += 1
            continue

        if line.startswith("|"):
            flush_paragraph()
            table_lines = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                table_lines.append(lines[index].strip())
                index += 1
            rows = [parse_table_row(value) for value in table_lines if not is_table_separator(value)]
            add_markdown_table(document, rows, wide=in_wide_section)
            continue

        if line.startswith("- ") or re.match(r"^\d+\.\s", line):
            flush_paragraph()
            is_number = bool(re.match(r"^\d+\.\s", line))
            item = re.sub(r"^(?:-\s+|\d+\.\s+)", "", line)
            paragraph = document.add_paragraph(style="List Number" if is_number else "List Bullet")
            add_inline(paragraph, item, 9.0)
            index += 1
            continue

        buffer.append(line)
        index += 1

    flush_paragraph()
    if in_code and code_lines:
        add_code_block(document, "\n".join(code_lines))


def add_cfo_memo(document: Document) -> None:
    document.add_heading("CFO decision memo", level=1)
    p = document.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run("TO  CFO  |  FROM  Data Analytics  |  DATE  23 December 2026")
    run.bold = True
    run.font.size = Pt(8.5)
    run.font.color.rgb = RGBColor.from_string(TEAL)
    callout = document.add_table(rows=1, cols=1)
    cell = callout.cell(0, 0)
    set_cell_shading(cell, NAVY)
    set_cell_margins(cell, top=190, bottom=190, start=220, end=220)
    p = cell.paragraphs[0]
    run = p.add_run("DECISION  |  Do not roll out blanket free delivery overnight.")
    run.bold = True
    run.font.size = Pt(13)
    run.font.color.rgb = RGBColor.from_string(WHITE)
    p = document.add_paragraph()
    add_inline(p, "Hold expansion until a pre-registered, targeted test demonstrates positive **fully loaded** night contribution. Meanwhile test minimum baskets, selective pricing and store-hour consolidation by city/store.")

    document.add_heading("Three pieces of evidence", level=2)
    evidence = [
        ("01  Night economics lose money", "−₹24.36 per night order versus +₹94.88 by day. The night result deducts ₹2,060,800 across all 896 enabled store-nights, including zero-order nights."),
        ("02  The offer drives frequency, not reach", "Night orders rose 14.85% per assigned user (95% CI 0.067–0.126; p=1.66e−10). Conversion moved only +0.04 pp (95% CI −0.79 to +0.88; p=.899); variable margin fell ₹7.75 per user."),
        ("03  Economics vary by city", "Hyderabad is lowest at −₹54.67 per night order. Night refunds are 2.72% of GMV versus 1.81% by day."),
    ]
    for heading, text in evidence:
        p = document.add_paragraph(style="List Bullet")
        add_inline(p, f"**{heading}:** {text}", 9.2)
    document.add_heading("Risks and decision gate", level=2)
    p = document.add_paragraph()
    add_inline(p, "Only eight post-launch weeks are observed; the four-week forecast is a short-range baseline. The night-user/daytime comparison is observational. Experiment margin is variable contribution before shared fixed overhead. **Gate scale-up on positive fully loaded margin** in a city-stratified follow-up with exposure, refund and service-level guardrails.")
    document.add_page_break()


def add_dashboard_companion(document: Document) -> None:
    document.add_page_break()
    document.add_heading("M5 · Interactive dashboard", level=1)
    paragraph = document.add_paragraph()
    add_inline(paragraph, "The public dashboard complements this report with interactive filters, charts, and order-level drill-down. Open it here: ")
    add_hyperlink(paragraph, "Zippto Night Owl live dashboard", "https://zipptonightowl-fxcjtrgdyr6uvtqp3w25uk.streamlit.app/")
    paragraph.add_run(".")

    dashboard_items = [
        ("FILTERS", "City · hour band · launch week (default 1–8) · experiment group"),
        ("CORE KPIs", "Delivered orders · net GMV · gross AOV · contribution/order · night repeat rate · on-time share"),
        ("DRILL-DOWN", "Orders by week, contribution by city/hour band, and order-level details"),
        ("DECISION TABS", "Experiment readout · daytime halo · four-week night forecast · safe Ask the Data templates"),
    ]
    table = document.add_table(rows=0, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    for index, (label, text) in enumerate(dashboard_items):
        cells = table.add_row().cells
        set_cell_shading(cells[0], NAVY)
        set_cell_shading(cells[1], WHITE if index % 2 == 0 else "F5F8FC")
        for cell in cells:
            set_cell_margins(cell, top=150, bottom=150, start=180, end=180)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cells[0].paragraphs[0]
        run = p.add_run(label)
        run.bold = True
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor.from_string(WHITE)
        p = cells[1].paragraphs[0]
        add_inline(p, text, 9.2)

    document.add_heading("How it connects to the report", level=2)
    paragraph = document.add_paragraph()
    add_inline(paragraph, "The dashboard uses the same cleaned delivered-order population and contribution-margin logic documented here. Its week filter defaults to the full eight-week launch period; changing filters updates the KPIs and drill-down together. The experiment readout remains an all-assigned-user intention-to-treat analysis.")
    document.add_page_break()


def add_sql_appendix(document: Document, sql_text: str) -> None:
    document.add_page_break()
    document.add_heading("Appendix · Executable DuckDB SQL", level=1)
    p = document.add_paragraph()
    add_inline(p, "These are the checked-in source queries used for the 12 business answers and bonus reconciliations. Run `python -m src.build_report` first to create the processed CSV views, then execute `sql/answers.sql` from the repository root.")
    blocks = re.split(r"(?m)^(?=-- (?:Q\d+:|Bonus:|Full-cost reconciliation))", sql_text)
    for block in blocks:
        block = block.strip()
        if not block or block.startswith("-- Run after"):
            continue
        if block.startswith("CREATE OR REPLACE VIEW"):
            continue
        first_line = block.splitlines()[0]
        title = first_line.lstrip("- ").strip()
        if title:
            document.add_heading(title.replace(":", " ·"), level=2)
        add_code_block(document, block)


def create_document() -> Path:
    markdown = SOURCE_REPORT.read_text(encoding="utf-8")
    sql_text = SOURCE_SQL.read_text(encoding="utf-8")
    document = Document()
    set_heading_styles(document)
    document.core_properties.title = "Zippto Night Owl — Night-Order Economics and Experiment Readout"
    document.core_properties.subject = "Decision report on overnight grocery delivery unit economics"
    document.core_properties.author = "Dhruv Joshi"
    document.core_properties.keywords = "Zippto, night delivery, contribution margin, experiment, data quality"

    with tempfile.TemporaryDirectory(prefix="zippto-report-") as temp_dir:
        temp = Path(temp_dir)
        pipeline = temp / "pipeline.png"
        margin = temp / "margin.png"
        experiment = temp / "experiment.png"
        forecast = temp / "forecast.png"
        make_pipeline_image(pipeline)
        make_margin_image(margin)
        make_experiment_image(experiment)
        make_forecast_image(forecast)

        add_cover(document)
        add_executive_pages(document, pipeline, margin)
        add_cfo_memo(document)
        add_contents(document)
        parse_markdown_report(
            document,
            markdown,
            {"pipeline": pipeline, "margin": margin, "experiment": experiment, "forecast": forecast},
        )
        add_sql_appendix(document, sql_text)
        add_header_footer(document)
        document.save(OUTPUT)
    return OUTPUT


if __name__ == "__main__":
    print(create_document())
