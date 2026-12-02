"""Calcula la página de cada título de nivel 1 y la guarda en toc_pages.json.

Se ejecuta entre dos pasadas de build_informe.py: la primera genera el DOCX con
marcadores "0" en el índice, Word lo exporta a PDF y este script localiza la
página real de cada epígrafe para que la segunda pasada escriba los números.

Los epígrafes de nivel 1 usan 14 pt; el cuerpo y el índice, 11 pt. Se buscan
solo los textos grandes para no confundirlos con las líneas del índice.
"""

from __future__ import annotations

import json

import pymupdf

from build_informe import PAGES, ROOT, collect_h1

PDF = ROOT / "TI3042_U4_Informe.pdf"
HEADING_MIN_SIZE = 13.0


def norm(text: str) -> str:
    return " ".join(text.split()).lower()


def big_lines(page):
    """Devuelve el texto de las líneas compuestas por tramos de 13 pt o más."""
    lines = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = [s for s in line.get("spans", []) if s["size"] >= HEADING_MIN_SIZE]
            if spans:
                lines.append(" ".join(s["text"] for s in spans))
    return " \n ".join(lines)


def main() -> None:
    doc = pymupdf.open(PDF)
    entries = collect_h1()
    pages = {}

    for title in entries:
        wanted = norm(title)
        found = None
        for index in range(2, doc.page_count):
            if wanted in norm(big_lines(doc[index])):
                found = index + 1
                break
        pages[title] = found if found is not None else 0
        if found is None:
            print(f"  AVISO: no se encontró «{title}»")

    PAGES.write_text(json.dumps(pages, ensure_ascii=False, indent=2), encoding="utf-8")
    for title, page in pages.items():
        print(f"  {page:>3}  {title}")


if __name__ == "__main__":
    main()
