"""Builds the Word document from part1.md and part2.md. See ../README.md for the order of commands.

Markup: "# " chapter, "#- " chapter before or after the numbered part, "## " section, "- " and "1. " lists,
"!fig file | caption", "!shot file | caption", "!table key | caption | widths" followed by rows,
"!rq1", "!rq2", "!box", "!page", "!toc", "!lof", "!lot", "!refs", [[passage the author must complete]].
"""
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH as ALIGN
from docx.enum.text import WD_COLOR_INDEX, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image

HERE = Path(__file__).parent
FIGURES = HERE.parent / "figures"
OUT = HERE.parent / "Kavach_Thesis_Review_240005.docx"
BLUE, LIGHT, NAVY = "4472C4", "D9E2F3", "1F3864"
FONT = "Times New Roman"

text = "\n".join((HERE / f).read_text(encoding="utf-8") for f in ("part1.md", "part2.md"))
doc = Document()
figures, tables = {}, {}
for line in text.splitlines():
    if m := re.match(r"!(?:fig|shot) (\S+)", line):
        figures[m[1]] = len(figures) + 1
    elif m := re.match(r"!table (\S+)", line):
        tables[m[1]] = len(tables) + 1


def number(match):
    kind, key = match[1], match[2]
    return f"Figure {figures[key]}" if kind == "fig" else f"Table {tables[key]}"


text = re.sub(r"@(fig|tab):(\w+)@", number, text)


def element(tag, **attributes):
    e = OxmlElement(tag)
    for k, v in attributes.items():
        e.set(qn("w:" + k), str(v))
    return e


def shade(properties, colour):
    properties.append(element("w:shd", val="clear", color="auto", fill=colour))


def style(name, size, bold=False, colour=None, before=0, after=0, align=None, keep=False, fill=None, line=None):
    s = doc.styles[name] if name in [x.name for x in doc.styles] else doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    s.font.name, s.font.size, s.font.bold, s.font.italic = FONT, Pt(size), bold, False
    fonts = s.element.get_or_add_rPr().get_or_add_rFonts()
    for a in list(fonts.attrib):
        if "Theme" in a:
            del fonts.attrib[a]
    for a in ("ascii", "hAnsi", "cs", "eastAsia"):
        fonts.set(qn("w:" + a), FONT)
    s.font.color.rgb = RGBColor.from_string(colour or "000000")
    f = s.paragraph_format
    f.space_before, f.space_after, f.keep_with_next = Pt(before), Pt(after), keep
    if line:
        f.line_spacing = line
    if align is not None:
        f.alignment = align
    if fill:
        shade(s.element.get_or_add_pPr(), fill)
    return s


style("Normal", 12, after=8, align=ALIGN.JUSTIFY, line=1.15)
style("Heading 1", 14, True, "FFFFFF", after=8, keep=True, fill=BLUE, align=ALIGN.LEFT).paragraph_format.page_break_before = True
style("Heading 2", 12, True, "000000", before=10, after=6, keep=True, fill=LIGHT, align=ALIGN.LEFT)
style("Caption", 9, True, "000000", before=2, after=10, align=ALIGN.CENTER)
style("List Bullet", 12, after=5, align=ALIGN.JUSTIFY, line=1.15)
style("List Number", 12, after=6, align=ALIGN.JUSTIFY, line=1.15)
style("Cell", 9.5, align=ALIGN.LEFT)
for name in ("toc 1", "toc 2", "table of figures"):
    s = style(name, 11 if name != "toc 1" else 11.5, after=1, align=ALIGN.LEFT)
    s.paragraph_format.tab_stops.add_tab_stop(Inches(6.5), 2, 1)
    if name == "toc 2":
        s.paragraph_format.left_indent = Inches(.25)

PATTERN = re.compile(r"(\*\*.+?\*\*|\*[^*\s][^*]*?\*|\[\[.+?\]\]|https?://\S+)")


def link(paragraph, url, size=None):
    rid = paragraph.part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), rid)
    run = paragraph.add_run(url)
    run.font.color.rgb, run.font.underline = RGBColor(0x05, 0x63, 0xC1), True
    if size:
        run.font.size = Pt(size)
    h.append(run._r)
    paragraph._p.append(h)


def write(paragraph, content, bold=False, colour=None):
    for part in PATTERN.split(content):
        if not part:
            continue
        if part.startswith("http"):
            link(paragraph, part)
            continue
        marks = re.match(r"^(\*\*|\*|\[\[)(.+?)(\*\*|\*|\]\])$", part)
        run = paragraph.add_run(f"[{marks[2]}]" if marks and marks[1] == "[[" else marks[2] if marks else part)
        run.bold = True if bold or (marks and marks[1] == "**") else None
        run.italic = True if marks and marks[1] == "*" else None
        if marks and marks[1] == "[[":
            run.font.highlight_color = WD_COLOR_INDEX.YELLOW
        if colour:
            run.font.color.rgb = RGBColor.from_string(colour)
    return paragraph


def field(paragraph, code, shown="1"):
    for kind, value in (("begin", None), (None, code), ("separate", None), ("text", shown), ("end", None)):
        run = paragraph.add_run()
        if kind == "text":
            run.text = value
        elif kind:
            run._r.append(element("w:fldChar", fldCharType=kind))
        else:
            instruction = OxmlElement("w:instrText")
            instruction.set(qn("xml:space"), "preserve")
            instruction.text = f" {value} "
            run._r.append(instruction)


def caption(label, content, n, above=False):
    p = doc.add_paragraph(style="Caption")
    p.paragraph_format.keep_with_next = above
    p.add_run(f"{label} ")
    field(p, f"SEQ {label} \\* ARABIC", str(n))
    p.add_run(f": {content}")


def picture(path, content, width=6.5, tallest=7.6):
    w, h = Image.open(path).size
    width = min(width, tallest * w / h)
    p = doc.add_paragraph()
    p.alignment, p.paragraph_format.keep_with_next, p.paragraph_format.space_after = ALIGN.CENTER, True, Pt(4)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    inline = p.add_run().add_picture(str(path), width=Inches(width))._inline
    inline.docPr.set("descr", content)
    properties = inline.graphic.graphicData.pic.spPr
    border = OxmlElement("a:ln")
    border.set("w", "9525")
    fill = OxmlElement("a:solidFill")
    colour = OxmlElement("a:srgbClr")
    colour.set("val", "D0CECE")
    fill.append(colour)
    border.append(fill)
    properties.append(border)


def borders(table, colour="BFC7D5"):
    b = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b.append(element(f"w:{side}", val="single", sz="4", space="0", color=colour))
    table._tbl.tblPr.append(b)


def cell_margins(table, top=70, side=100):
    m = OxmlElement("w:tblCellMar")
    for name, value in (("top", top), ("left", side), ("bottom", top), ("right", side)):
        m.append(element(f"w:{name}", w=value, type="dxa"))
    table._tbl.tblPr.append(m)


def grid(rows, widths):
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
    borders(t)
    cell_margins(t)
    total = sum(widths)
    for i, w in enumerate(widths):
        t.columns[i].width = Inches(6.5 * w / total)
    for r, row in enumerate(rows):
        properties = t.rows[r]._tr.get_or_add_trPr()
        properties.append(element("w:cantSplit"))
        if r == 0:
            properties.append(element("w:tblHeader"))
        for c, content in enumerate(row):
            cell = t.cell(r, c)
            cell.width = Inches(6.5 * widths[c] / total)
            p = cell.paragraphs[0]
            p.style = doc.styles["Cell"]
            write(p, content, bold=r == 0 or c == 0, colour="FFFFFF" if r == 0 else None)
            if len(rows) <= 10 or r < 3 or r == len(rows) - 2:
                p.paragraph_format.keep_with_next = True
            if r == len(rows) - 1:
                p.paragraph_format.keep_with_next = True
            fill = NAVY if r == 0 else "F3F6FB" if r % 2 == 0 else None
            if fill:
                shade(cell._tc.get_or_add_tcPr(), fill)


def boxed(content, colour, fill, italic=True):
    p = doc.add_paragraph()
    write(p, content, bold=True, colour=colour)
    for run in p.runs:
        run.italic = italic
    properties = p._p.get_or_add_pPr()
    b = OxmlElement("w:pBdr")
    for side in ("top", "left", "bottom", "right"):
        b.append(element(f"w:{side}", val="single", sz="6", space="6", color=colour))
    properties.append(b)
    shade(properties, fill)
    p.paragraph_format.left_indent = p.paragraph_format.right_indent = Inches(.12)
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(8), Pt(12)


# --- References: only entries that the text cites -------------------------------------------------------------------
def entries():
    found = {}
    for line in (HERE / "references.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([A-Z].*?)\s\(?(\d{4}|n\.d\.)([a-c]?)", line)
        if m and not line.startswith(("APA", "Build")):
            found[line] = (m[1], m[2] + m[3])
    return found


def cited():
    body = re.sub(r"\s+", " ", text)
    keep = []
    for entry, (authors, year) in entries().items():
        first = authors.split(",")[0].strip()
        if "Act" in first:
            hit = first.split(" (")[0] in body
        else:
            first = re.sub(r"\.$", "", first.split(" (")[0]).strip()
            start = re.escape(first) if first[0].isupper() else first
            hit = re.search(start + r"[^.;()]{0,60}?(?:et al\.)?[^.;()\d]{0,12}\(?(?:\d{4}[a-c]?, )*" + re.escape(year) + r"(?![a-c\d])", body)
        if hit:
            keep.append(entry)
    return sorted(keep, key=str.casefold)


def references():
    for entry in cited():
        p = doc.add_paragraph()
        p.alignment = ALIGN.LEFT
        p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Inches(.5), Inches(-.5)
        write(p, entry)


# --- Cover -----------------------------------------------------------------------------------------------------------
def centred(content, size, colour, bold=False, after=0, before=0):
    p = doc.add_paragraph()
    p.alignment, p.paragraph_format.space_after, p.paragraph_format.space_before = ALIGN.CENTER, Pt(after), Pt(before)
    p.paragraph_format.line_spacing = 1.0
    run = p.add_run(content)
    run.font.size, run.bold, run.font.color.rgb = Pt(size), bold, RGBColor.from_string(colour)
    return p


def cover():
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.left_margin = section.right_margin = section.top_margin = section.bottom_margin = Inches(1)
    section.different_first_page_header_footer = True
    section.header_distance, section.footer_distance = Inches(.5), Inches(0)
    p = centred("", 8, "000000", after=26, before=10)
    p.add_run().add_picture(str(FIGURES / "logos.png"), width=Inches(4.6))._inline.docPr.set("descr", "Softwarica College of IT and E-Commerce in collaboration with Coventry University")
    centred("Design, Implementation and Evaluation of", 14, "7F7F7F", after=2)
    centred("KAVACH PAYMENT ECOSYSTEM", 26, "0B0B5C", True, after=4)
    centred("AI-Powered Predictive Autoscaling for Resilient Digital Payment APIs", 15, "2E74B5")
    p = centred("Under Flash-Crowd and Attack-Like Traffic", 15, "2E74B5", after=14)
    properties = p._p.get_or_add_pPr()
    line = OxmlElement("w:pBdr")
    line.append(element("w:bottom", val="single", sz="12", space="8", color=NAVY))
    properties.append(line)
    p.paragraph_format.left_indent = p.paragraph_format.right_indent = Inches(1.0)
    centred("with short-term forecasting, adaptive headroom and a double-entry ledger", 12.5, "7F7F7F")
    centred("in a closed sandbox on Kubernetes", 12.5, "7F7F7F", after=22)
    p = centred("", 8, "000000", after=26)
    p.add_run().add_picture(str(FIGURES / "cover.png"), width=Inches(5.6))._inline.docPr.set("descr", "Illustration: a telephone, a protected computer, containers and rising demand")
    t = doc.add_table(rows=1, cols=2)
    t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
    left = [("SUBMITTED BY", 11, "000000", True), ("Sushant Dhakal", 14, "595959", False), ("Student ID: 240005", 12, "595959", False)]
    right = [("SUBMITTED TO", 11, "000000", True), ("Manoj Shrestha", 14, "595959", False), ("Draft for review, 16 December 2026", 12, "595959", False)]
    for i, lines in enumerate((left, right)):
        cell = t.cell(0, i)
        cell.width = Inches(3)
        for k, (content, size, colour, bold) in enumerate(lines):
            p = cell.paragraphs[0] if k == 0 else cell.add_paragraph()
            p.alignment, p.paragraph_format.space_after, p.paragraph_format.line_spacing = ALIGN.CENTER, Pt(3), 1.0
            run = p.add_run(content)
            run.font.size, run.bold, run.font.color.rgb = Pt(size), bold, RGBColor.from_string(colour)
        if i == 0:
            b = OxmlElement("w:tcBorders")
            b.append(element("w:right", val="single", sz="12", space="0", color="A6A6A6"))
            cell._tc.get_or_add_tcPr().append(b)
    footer = section.first_page_footer
    bar = footer.add_table(1, 1, Inches(8.6))
    bar.autofit = False
    bar._tbl.tblPr.append(element("w:tblInd", w=-1440, type="dxa"))
    bar.rows[0].height = Inches(.32)
    bar.cell(0, 0).width = Inches(8.7)
    shade(bar.cell(0, 0)._tc.get_or_add_tcPr(), "0B0B5C")
    first = footer.paragraphs[0]
    first._p.getparent().remove(first._p)
    last = footer.add_paragraph()
    last.paragraph_format.space_after, last.paragraph_format.line_spacing = Pt(0), Pt(1)
    header = section.header.paragraphs[0]
    header.alignment = ALIGN.RIGHT
    field(header, "PAGE")


# --- Body ------------------------------------------------------------------------------------------------------------
def restart_numbers():
    """A new numbered list that begins at 1."""
    numbering = doc.part.numbering_part.element
    source = doc.styles["List Number"].element.pPr.numPr.numId.val
    abstract = next(n for n in numbering.findall(qn("w:num")) if n.get(qn("w:numId")) == str(source)).find(qn("w:abstractNumId")).get(qn("w:val"))
    new = numbering.add_num(int(abstract))
    new.add_lvlOverride(0).add_startOverride(1)
    return new.numId


def body():
    lines, i, numbered = text.splitlines(), 0, None
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not re.match(r"\d+\. ", line):
            numbered = None if line else numbered
        if not line:
            continue
        if line.startswith(("# ", "#- ")):
            doc.add_paragraph(line.split(" ", 1)[1], style="Heading 1")
        elif line.startswith("## "):
            doc.add_paragraph(line[3:], style="Heading 2")
        elif line.startswith("- "):
            write(doc.add_paragraph(style="List Bullet"), line[2:])
        elif m := re.match(r"\d+\. (.*)", line):
            numbered = numbered or restart_numbers()
            p = write(doc.add_paragraph(style="List Number"), m[1])
            p._p.get_or_add_pPr().get_or_add_numPr().get_or_add_numId().val = numbered
            p._p.pPr.numPr.get_or_add_ilvl().val = 0
        elif line.startswith(("!fig ", "!shot ")):
            key, content = [x.strip() for x in line.split(" ", 1)[1].split("|")]
            image = FIGURES / "review" / f"shot-{key}.png" if line.startswith("!shot") else FIGURES / f"{key}.png"
            if line.startswith("!shot") and (FIGURES / "cluster" / image.name).exists():
                image = FIGURES / "cluster" / image.name
            picture(image, content, width=6.5 if line.startswith("!fig") else 6.2)
            caption("Figure", content, figures[key])
        elif line.startswith("!table "):
            key, content, widths = [x.strip() for x in line[7:].split("|")]
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            grid(rows, [int(w) for w in widths.split(",")])
            caption("Table", content, tables[key])
        elif line.startswith("!rq1 "):
            boxed(line[5:], "2E5FA8", "EEF3FB")
        elif line.startswith("!rq2 "):
            boxed(line[5:], "B03A2E", "FCF1EF")
        elif line.startswith("!box "):
            boxed(line[5:], "7F6000", "FFF8E1", italic=False)
        elif line == "!page":
            doc.paragraphs[-1].add_run().add_break(__import__("docx.enum.text", fromlist=["WD_BREAK"]).WD_BREAK.PAGE)
        elif line in ("!toc", "!lof", "!lot"):
            code = {"!toc": 'TOC \\o "1-2" \\h \\z', "!lof": 'TOC \\h \\z \\c "Figure"', "!lot": 'TOC \\h \\z \\c "Table"'}[line]
            field(doc.add_paragraph(), code, "Right-click here and choose Update Field.")
        elif line == "!refs":
            references()
        else:
            write(doc.add_paragraph(), line)


def check_citations():
    """Every name and year in the text must lead to an entry."""
    known = cited()
    plain = re.sub(r"!table card.*?\n\n", "", text, flags=re.S)
    years = r"(?:(?:19|20)\d\d[a-c]?|n\.d\.)"
    for m in sorted(set(re.findall(r"([A-Z][\w’'-]+)(?: et al\.| (?:and|&) [A-Z][\w-]+(?:-[A-Z]\w+)?|, [A-Z]\w+, (?:and|&) \w+)?,? \(?(" + years + ")", plain))):
        name, year = m
        if not any(name in e.split("(")[0] and year in e for e in known):
            print("  no entry:", name, year)
    print(len(known), "references cited")


cover()
body()
check_citations()
core = doc.core_properties
core.author, core.title, core.subject = "Sushant Dhakal", "AI-Powered Predictive Autoscaling for Resilient Digital Payment APIs", "Thesis draft for review"
core.comments = ""
doc.save(OUT)
words = len(re.findall(r"\w+", text))
print(OUT.name, len(figures), "figures", len(tables), "tables", words, "words")
if "--cited" in sys.argv:
    print("\n".join(cited()))
