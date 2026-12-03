"""Construye el informe de la Unidad 4 sobre la plantilla oficial de INACAP.

Uso:
    python informe/tools/build_informe.py

Toma `informe/referencia/TI3042_U4_Plantilla_Informe.docx` como documento base,
conserva su portada, encabezado, pie y tabla de contenidos, y reemplaza el
contenido de ejemplo por los capítulos redactados en `informe/src`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import (
    WD_ALIGN_PARAGRAPH,
    WD_LINE_SPACING,
    WD_TAB_ALIGNMENT,
    WD_TAB_LEADER,
)
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
IMG = ROOT / "img"
TEMPLATE = ROOT / "referencia" / "TI3042_U4_Plantilla_Informe.docx"
OUT = ROOT / "TI3042_U4_Informe.docx"
PAGES = ROOT / "toc_pages.json"

TITLE = "Sistema de telemetría vehicular IoT con ESP32 y AWS"
FOOTER_TITLE = "Telemetría vehicular IoT con ESP32 y AWS"

NAVY = RGBColor(0x1B, 0x2A, 0x41)
BORDER = "BFC7D1"
HEADER_FILL = "E8EDF2"
CODE_FILL = "F4F6F9"

# Campos de la portada que no dependen de nosotros y quedan marcados.
COVER_REPLACEMENTS = {
    "Título": TITLE,
    "Sección: ": "Sección: [Completar sección]",
    " Nombre y apellidos": " [Completar nombre y apellidos]",
    "Nombre de los integrantes del grupo:": (
        "Nombre de los integrantes del grupo: [Completar integrantes]"
    ),
    "Fecha de entrega": "Fecha de entrega: Diciembre de 2026",
    " (Mes y Año)": "",
    "Sede, Chile": "Sede: [Completar sede], Chile",
}


# --------------------------------------------------------------------------
# Utilidades de formato
# --------------------------------------------------------------------------


def set_run_font(run, name=None, size=None, bold=None, italic=None, color=None):
    if name:
        run.font.name = name
        rpr = run._element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.append(rfonts)
        for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rfonts.set(qn(attr), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color


INLINE = re.compile(r"(\*\*.+?\*\*|\*[^*]+?\*|`[^`]+?`)")


def add_runs(paragraph, text, size=None, color=None, base_bold=False):
    """Agrega texto con soporte de **negrita**, *cursiva* y `código`."""
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            run = paragraph.add_run(part[2:-2])
            set_run_font(run, size=size, bold=True, color=color)
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            run = paragraph.add_run(part[1:-1])
            set_run_font(run, size=size, italic=True, color=color)
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            run = paragraph.add_run(part[1:-1])
            set_run_font(run, name="Consolas", size=(size - 1) if size else 9.5, color=color)
        else:
            run = paragraph.add_run(part)
            set_run_font(run, size=size, bold=True if base_bold else None, color=color)


def shade(cell, hex_fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def set_cell_margins(table, top=40, bottom=40, left=80, right=80):
    tbl_pr = table._tbl.tblPr
    old = tbl_pr.find(qn("w:tblCellMar"))
    if old is not None:
        tbl_pr.remove(old)
    mar = OxmlElement("w:tblCellMar")
    for side, value in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        mar.append(node)
    tbl_pr.insert_element_before(
        mar, "w:tblLook", "w:tblCaption", "w:tblDescription"
    )


def set_table_borders(table, color=BORDER, size=4):
    tbl_pr = table._tbl.tblPr
    old = tbl_pr.find(qn("w:tblBorders"))
    if old is not None:
        tbl_pr.remove(old)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), str(size))
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), color)
        borders.append(node)
    tbl_pr.insert_element_before(
        borders, "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook",
        "w:tblCaption", "w:tblDescription",
    )


def set_repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def no_split(row):
    tr_pr = row._tr.get_or_add_trPr()
    cant = OxmlElement("w:cantSplit")
    cant.set(qn("w:val"), "true")
    tr_pr.append(cant)


# --------------------------------------------------------------------------
# Plantilla: portada, encabezado y limpieza
# --------------------------------------------------------------------------


def replace_text_nodes(doc, mapping):
    """Reemplaza textos exactos en todo el documento, incluidas cajas de texto."""
    changed = 0
    for node in doc.element.body.iter(qn("w:t")):
        text = node.text or ""
        if text in mapping:
            node.text = mapping[text]
            changed += 1
    return changed


def shrink_cover_title(doc, title, size_pt=18):
    targets = {title, "INFORME FACTIBILIDAD IMPLEMENTATIVA"}
    for node in doc.element.body.iter(qn("w:t")):
        if (node.text or "") not in targets:
            continue
        run = node.getparent()
        if run is None or run.tag != qn("w:r"):
            continue
        rpr = run.find(qn("w:rPr"))
        if rpr is None:
            rpr = OxmlElement("w:rPr")
            run.insert(0, rpr)
        for tag in ("w:sz", "w:szCs"):
            old = rpr.find(qn(tag))
            if old is not None:
                rpr.remove(old)
        sz = OxmlElement("w:sz")
        sz.set(qn("w:val"), str(int(size_pt * 2)))
        szcs = OxmlElement("w:szCs")
        szcs.set(qn("w:val"), str(int(size_pt * 2)))
        rpr.append(sz)
        rpr.append(szcs)


def split_cover_title(doc, line1, line2):
    """Divide el título de la portada en dos líneas para que no se desborde."""
    import copy

    for node in list(doc.element.body.iter(qn("w:t"))):
        if (node.text or "") != TITLE:
            continue
        run = node.getparent()
        if run is None or run.tag != qn("w:r"):
            continue
        rpr = run.find(qn("w:rPr"))
        node.text = line1

        extra = OxmlElement("w:r")
        if rpr is not None:
            extra.append(copy.deepcopy(rpr))
        extra.append(OxmlElement("w:br"))
        tail = OxmlElement("w:t")
        tail.set(qn("xml:space"), "preserve")
        tail.text = line2
        extra.append(tail)
        run.addnext(extra)


def collect_h1():
    """Lista los títulos de nivel 1 en el orden en que se insertan."""
    entries = []
    for path in sorted(SRC.glob("*.txt")):
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("# "):
                entries.append(stripped[2:].strip())
    return entries


def load_pages():
    if not PAGES.exists():
        return {}
    return json.loads(PAGES.read_text(encoding="utf-8"))


def add_static_toc(doc, entries, pages):
    """Escribe el índice como texto: título, puntos guía y número de página."""
    for title in entries:
        paragraph = doc.add_paragraph(style="toc 1")
        paragraph.paragraph_format.space_after = Pt(6)
        paragraph.paragraph_format.left_indent = Cm(0)
        paragraph.paragraph_format.tab_stops.add_tab_stop(
            Cm(16.3), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
        )
        run = paragraph.add_run(title)
        set_run_font(run, size=11)
        tab_run = paragraph.add_run()
        tab_run.add_tab()
        page_run = paragraph.add_run(" " + str(pages.get(title, "0")))
        set_run_font(page_run, size=11)


def replace_footer_title(doc):
    for section in doc.sections:
        for paragraph in section.footer.paragraphs:
            for run in paragraph.runs:
                if "Título del Proyecto" in run.text:
                    run.text = run.text.replace("Título del Proyecto", FOOTER_TITLE)


def remove_frame(element):
    """Elimina w:framePr (marco flotante) de un estilo o párrafo."""
    ppr = element.find(qn("w:pPr"))
    if ppr is not None:
        frame = ppr.find(qn("w:framePr"))
        if frame is not None:
            ppr.remove(frame)


def set_outline_level(style, level):
    ppr = style.element.find(qn("w:pPr"))
    if ppr is None:
        ppr = OxmlElement("w:pPr")
        style.element.append(ppr)
    old = ppr.find(qn("w:outlineLvl"))
    if old is not None:
        ppr.remove(old)
    node = OxmlElement("w:outlineLvl")
    node.set(qn("w:val"), str(level))
    ppr.append(node)


def tune_styles(doc):
    styles = doc.styles

    # La plantilla trae numeración automática en Título1 y Estilo5; nuestros
    # epígrafes ya incluyen la numeración (I., II.1, III.1.1), así que se quita.
    for name in ("Título1", "Estilo5"):
        style = styles[name]
        ppr = style.element.find(qn("w:pPr"))
        if ppr is not None:
            numpr = ppr.find(qn("w:numPr"))
            if numpr is not None:
                ppr.remove(numpr)

    h1 = styles["Título1"]
    h1.font.size = Pt(14)
    h1.font.bold = True
    h1.font.color.rgb = RGBColor(0, 0, 0)
    h1.paragraph_format.keep_with_next = True
    h1.paragraph_format.space_before = Pt(10)
    h1.paragraph_format.space_after = Pt(6)
    h1.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    set_outline_level(h1, 0)

    h2 = styles["Estilo5"]
    h2.font.size = Pt(12)
    h2.font.bold = True
    h2.font.color.rgb = RGBColor(0, 0, 0)
    h2.paragraph_format.keep_with_next = True
    h2.paragraph_format.space_before = Pt(8)
    h2.paragraph_format.space_after = Pt(3)
    h2.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    set_outline_level(h2, 1)

    body = styles["Estilo4"]
    body.font.size = Pt(11)
    body.font.color.rgb = RGBColor(0, 0, 0)
    body.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    body.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    body.paragraph_format.space_before = Pt(0)
    body.paragraph_format.space_after = Pt(6)

    table_title = styles["TABLA TÍTULO"]
    table_title.font.size = Pt(10)
    table_title.font.bold = True
    table_title.font.color.rgb = NAVY
    # La plantilla define este estilo como marco flotante (w:framePr), lo que
    # desprende los encabezados de tabla y los dibuja fuera de su tabla.
    remove_frame(table_title.element)
    table_title.paragraph_format.keep_with_next = True
    table_title.paragraph_format.space_before = Pt(8)
    table_title.paragraph_format.space_after = Pt(3)

    caption = styles["PIE DE FOTO"]
    caption.font.size = Pt(9)
    caption.font.italic = True
    caption.paragraph_format.space_before = Pt(3)
    caption.paragraph_format.space_after = Pt(10)

    # Las referencias se alinean a la izquierda: con justificación, las URL
    # largas abren espacios enormes entre palabras.
    refs = styles["BIBLIOGRAFÍA 1"]
    refs.font.size = Pt(11)
    refs.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    refs.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE

    if "Subtitulo3" not in [s.name for s in styles]:
        from docx.enum.style import WD_STYLE_TYPE

        sub3 = styles.add_style("Subtitulo3", WD_STYLE_TYPE.PARAGRAPH)
        sub3.base_style = styles["Estilo5"]
        sub3.font.size = Pt(11)
        sub3.font.bold = True
        sub3.paragraph_format.space_before = Pt(6)
        sub3.paragraph_format.space_after = Pt(2)
        sub3.paragraph_format.keep_with_next = True
        sub3.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        set_outline_level(sub3, 2)


def strip_template_body(doc):
    """Conserva portada y título «Contenido»; elimina el resto de la plantilla."""
    body = doc.element.body
    children = list(body)
    keep_until = None
    for idx, child in enumerate(children):
        if child.tag != qn("w:p"):
            continue
        if "".join(child.itertext()).strip().startswith("Contenido"):
            keep_until = idx
    if keep_until is None:
        raise RuntimeError("No se encontró el título «Contenido» de la plantilla.")

    for child in children[keep_until + 1 :]:
        if child.tag == qn("w:sectPr"):
            continue
        body.remove(child)

    for paragraph in doc.paragraphs:
        remove_frame(paragraph._p)


# --------------------------------------------------------------------------
# Bloques de contenido
# --------------------------------------------------------------------------


def add_paragraph(doc, text, style="Estilo4"):
    paragraph = doc.add_paragraph(style=style)
    add_runs(paragraph, text)
    return paragraph


def add_bullets(doc, items):
    for text in items:
        paragraph = doc.add_paragraph(style="Estilo4")
        paragraph.paragraph_format.left_indent = Cm(0.75)
        paragraph.paragraph_format.first_line_indent = Cm(-0.45)
        paragraph.paragraph_format.space_after = Pt(3)
        run = paragraph.add_run("•\t")
        set_run_font(run, size=11)
        add_runs(paragraph, text)


def add_numbered(doc, items):
    for number, text in items:
        paragraph = doc.add_paragraph(style="Estilo4")
        paragraph.paragraph_format.left_indent = Cm(0.75)
        paragraph.paragraph_format.first_line_indent = Cm(-0.75)
        paragraph.paragraph_format.space_after = Pt(3)
        run = paragraph.add_run(f"{number}.\t")
        set_run_font(run, size=11)
        add_runs(paragraph, text)


def set_repeat_header(row):
    """Marca la fila para que Word la repita al continuar la tabla."""
    tr_pr = row._tr.get_or_add_trPr()
    node = OxmlElement("w:tblHeader")
    node.set(qn("w:val"), "true")
    tr_pr.append(node)


def no_split(row):
    """Impide que una fila se parta entre dos páginas."""
    tr_pr = row._tr.get_or_add_trPr()
    if tr_pr.find(qn("w:cantSplit")) is None:
        tr_pr.append(OxmlElement("w:cantSplit"))


def keep_table_together(table):
    """Mantiene unida una tabla corta usando «conservar con el siguiente»."""
    for row in table.rows[:-1]:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.keep_with_next = True


def add_table_spacer(doc, points=6):
    """Separación vertical después de una tabla."""
    spacer = doc.add_paragraph()
    fmt = spacer.paragraph_format
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(0)
    fmt.line_spacing = Pt(points)
    spacer.add_run("").font.size = Pt(4)


def add_table(doc, rows, caption=None):
    if caption:
        paragraph = doc.add_paragraph(caption, style="TABLA TÍTULO")
        remove_frame(paragraph._p)
    headers, data = rows[0], rows[1:]
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    set_cell_margins(table)

    lengths = []
    minimums = []
    for idx in range(len(headers)):
        cells = [headers[idx]] + [row[idx] for row in data if idx < len(row)]
        longest = max(len(cell) for cell in cells)
        longest_word = max(len(word) for cell in cells for word in cell.split())
        lengths.append(max(min(longest, 60), 6))
        # Ancho mínimo para que ninguna palabra del encabezado se parta.
        minimums.append(0.24 * longest_word + 0.45)

    total = sum(lengths)
    widths = [16.4 * value / total for value in lengths]
    widths = [max(width, low) for width, low in zip(widths, minimums)]

    # Si los mínimos exceden el ancho útil, el recorte se reparte en
    # proporción al ancho de cada columna, no por partes iguales.
    while sum(widths) > 16.4:
        flexibles = [
            idx
            for idx, (width, low) in enumerate(zip(widths, minimums))
            if width > low + 0.01
        ]
        if not flexibles:
            break
        excess = sum(widths) - 16.4
        pool = sum(widths[idx] for idx in flexibles)
        for idx in flexibles:
            widths[idx] = max(
                minimums[idx], widths[idx] - excess * widths[idx] / pool
            )

    def fill_row(row, values, header=False):
        for idx, value in enumerate(values):
            cell = row.cells[idx]
            cell.width = Cm(widths[idx])
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.style = doc.styles["TABLA TÍTULO" if header else "TABLA PÁRRAFO"]
            remove_frame(paragraph._p)
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if header else WD_ALIGN_PARAGRAPH.LEFT
            add_runs(
                paragraph,
                value,
                size=10,
                color=NAVY if header else RGBColor(0, 0, 0),
                base_bold=header,
            )
            if header:
                shade(cell, HEADER_FILL)

    fill_row(table.rows[0], headers, header=True)
    for values in data:
        row = table.add_row()
        fill_row(row, values)

    # El encabezado se repite cuando la tabla continúa en otra página y las
    # filas no se parten a la mitad.
    set_repeat_header(table.rows[0])
    for row in table.rows:
        no_split(row)
    # Las tablas cortas se mantienen completas en una sola página.
    if len(table.rows) <= 8:
        keep_table_together(table)
    add_table_spacer(doc)


def add_picture(doc, path, width_cm):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.keep_with_next = True
    run = paragraph.add_run()
    run.add_picture(str(path), width=Cm(width_cm))


def add_grid2(doc, left, right, caption):
    table = doc.add_table(rows=1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for idx, path in enumerate((left, right)):
        cell = table.rows[0].cells[idx]
        cell.width = Cm(8.0)
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.add_run().add_picture(str(path), width=Cm(6.0))
    add_caption(doc, caption)


def add_caption(doc, text):
    paragraph = doc.add_paragraph(style="PIE DE FOTO")
    add_runs(paragraph, text, size=9)
    for run in paragraph.runs:
        run.italic = True


def add_code(doc, lines):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table, color="D5DCE4", size=4)
    set_cell_margins(table, top=60, bottom=60, left=120, right=120)
    cell = table.rows[0].cells[0]
    cell.width = Cm(16.4)
    shade(cell, CODE_FILL)
    cell.text = ""
    for idx, line in enumerate(lines):
        paragraph = cell.paragraphs[0] if idx == 0 else cell.add_paragraph()
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        run = paragraph.add_run(line if line else " ")
        set_run_font(run, name="Consolas", size=8.2, color=NAVY)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(4)
    spacer.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE


# --------------------------------------------------------------------------
# Parser de Markdown
# --------------------------------------------------------------------------


SPECIAL = ("#", "|", "- ", "```", "@caption", "@@grid2", "![")


def asset(rel):
    candidate = (ROOT / rel).resolve()
    if candidate.exists():
        return candidate
    return (ROOT.parent / rel).resolve()


def is_numbered(line):
    return re.match(r"^\d+\.\s+", line) is not None


def build():
    doc = Document(str(TEMPLATE))

    replaced = replace_text_nodes(doc, COVER_REPLACEMENTS)
    shrink_cover_title(doc, TITLE)
    split_cover_title(doc, "Sistema de telemetría vehicular IoT", "con ESP32 y AWS")
    replace_footer_title(doc)
    tune_styles(doc)
    strip_template_body(doc)
    add_static_toc(doc, collect_h1(), load_pages())

    pending_caption = None
    in_references = False
    first_heading = True

    for path in sorted(SRC.glob("*.txt")):
        lines = path.read_text(encoding="utf-8").splitlines()
        i = 0
        while i < len(lines):
            stripped = lines[i].strip()

            if not stripped:
                i += 1
                continue

            if stripped.startswith("```"):
                block = []
                i += 1
                while i < len(lines) and not lines[i].strip().startswith("```"):
                    block.append(lines[i].rstrip())
                    i += 1
                i += 1
                add_code(doc, block)
                continue

            if stripped.startswith("### "):
                paragraph = doc.add_paragraph(style="Subtitulo3")
                add_runs(paragraph, stripped[4:].strip(), base_bold=True)
                i += 1
                continue

            if stripped.startswith("## "):
                paragraph = doc.add_paragraph(style="Estilo5")
                add_runs(paragraph, stripped[3:].strip(), base_bold=True)
                i += 1
                continue

            if stripped.startswith("# "):
                text = stripped[2:].strip()
                paragraph = doc.add_paragraph(style="Título1")
                add_runs(paragraph, text)
                if first_heading:
                    paragraph.paragraph_format.page_break_before = True
                    first_heading = False
                in_references = text.lower().startswith("referencias")
                i += 1
                continue

            if stripped.startswith("@caption "):
                pending_caption = stripped[len("@caption "):].strip()
                i += 1
                continue

            if stripped.startswith("@@grid2 "):
                parts = [part.strip() for part in stripped[len("@@grid2 "):].split("|")]
                add_grid2(doc, asset(parts[0]), asset(parts[1]), parts[2])
                i += 1
                continue

            if stripped.startswith("!["):
                match = re.match(r"!\[(.+?)\]\((.+?)\)", stripped)
                if match:
                    add_picture(doc, asset(match.group(2)), 15.4)
                    add_caption(doc, match.group(1))
                    i += 1
                    continue

            if stripped.startswith("|"):
                block = []
                while i < len(lines) and lines[i].strip().startswith("|"):
                    block.append(lines[i].strip())
                    i += 1
                rows = []
                for raw in block:
                    cells = [cell.strip() for cell in raw.strip("|").split("|")]
                    if all(re.fullmatch(r":?-{2,}:?", cell) for cell in cells):
                        continue
                    rows.append(cells)
                if rows:
                    add_table(doc, rows, caption=pending_caption)
                    pending_caption = None
                continue

            if stripped.startswith("- "):
                items = []
                while i < len(lines) and lines[i].strip().startswith("- "):
                    items.append(lines[i].strip()[2:].strip())
                    i += 1
                add_bullets(doc, items)
                continue

            if is_numbered(stripped):
                items = []
                while i < len(lines) and is_numbered(lines[i].strip()):
                    match = re.match(r"^(\d+)\.\s+(.*)$", lines[i].strip())
                    items.append((match.group(1), match.group(2)))
                    i += 1
                add_numbered(doc, items)
                continue

            block = [stripped]
            i += 1
            while i < len(lines):
                nxt = lines[i].strip()
                if not nxt or nxt.startswith(SPECIAL) or is_numbered(nxt):
                    break
                block.append(nxt)
                i += 1
            text = " ".join(block)
            if in_references:
                paragraph = doc.add_paragraph(style="BIBLIOGRAFÍA 1")
                add_runs(paragraph, text)
                paragraph.paragraph_format.space_after = Pt(6)
            else:
                add_paragraph(doc, text)

    doc.save(OUT)
    print(f"OK: {OUT}")
    print(f"    {OUT.stat().st_size / 1024:.0f} KB")
    print(f"    reemplazos en portada: {replaced}")


if __name__ == "__main__":
    build()


