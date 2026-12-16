# Thesis draft

- `Kavach_Thesis_Draft_240005.docx` and PDF preserve the earlier draft.
- `Kavach_Thesis_Review_240005.docx` and PDF are the revised review copy. The current sources build this version. The build uses the five deployed portal screenshots in `figures/cluster` and the other six in `figures/review` from local verification, including a restored database and training checks. They are outside the formal comparison.
- Author, ethics and study results still need completion. Reconcile any separate Word edits with the review copy before submission.
- `source/part1.md`, `source/part2.md`: the text. Yellow passages `[[…]]` must be completed by the author.
- `source/references.md`: checked references. Only those cited in the text reach the bibliography.
- `figures/`: diagrams, charts and pictures of the running system.

Edit either the Word file or the text files, not both: building again replaces the Word file.

Build, from `source/`:

    python diagrams.py
    node shoot.mjs "<full path>/diagrams.html" "<full path>/figures"    (from `frontend`, needs Chrome)
    uv run --no-project --with matplotlib python charts.py
    uv run --no-project --with python-docx --with pillow python build.py
    powershell -ExecutionPolicy Bypass -File update_fields.ps1 ../Kavach_Thesis_Review_240005.docx -PdfDir <folder>

The last command opens Word and updates the contents, the lists and the page numbers.
