# Informe de la Unidad 4

El informe se escribe en Markdown y se convierte a DOCX sobre la plantilla
oficial de INACAP.

- `src/` — capítulos en Markdown (`01_intro.md` … `06_cierre.md`).
- `img/` — figuras y capturas usadas en el documento.
- `referencia/` — plantilla, guía y rúbrica del profesor (no se versiona).
- `tools/build_informe.py` — genera `TI3042_U4_Informe.docx`.
- `tools/compute_toc_pages.py` — calcula la página de cada título para el índice.
- `toc_pages.json` — páginas del índice (se regenera, no se edita a mano).

## Generación

```powershell
python tools/build_informe.py
```

El índice es texto estático. Para recalcular sus números:

1. Ejecutar `python tools/build_informe.py`.
2. Abrir `TI3042_U4_Informe.docx` en Word y exportarlo a
   `TI3042_U4_Informe.pdf`.
3. Ejecutar `python tools/compute_toc_pages.py`.
4. Repetir los pasos 1 y 2: el DOCX queda con los números definitivos.

El documento final debe mantenerse en un máximo de 25 páginas.
