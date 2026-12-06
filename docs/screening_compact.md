# V1.2.1 compact screening report

The default screening pipeline now reads the original Sheet2 framework from
inputs/framework_sheet2_snapshot.xlsx (override with --framework). It requires
38 parent indicators matching the existing rule IDs. The JSON preserves the
framework and all original indicator entries per study. Evidence is projected
onto the parent indicator; a clue does not mean the indicator passes. Unknown
and deferred are not scores. Explicit negative evidence can also be a clue.

The HTML opens with the dataset overview. Two additional tabs show the original
38-indicator matrix and individual dataset details. Click a matrix cell to
open the matching indicator and its evidence. The Excel report includes a
38 original indicators sheet with source links. The dataset CSV stays compact.
Quality assessment remains a separate mode.

To reproduce:
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe screening.py --studies ST002773 ST001430 ST002351 ST002331 ST000763 ST002081 --out outputs/screen_compact_new.json
```

No raw spectra are downloaded or verified; numeric table probes are bounded.
This is a screening aid, not a validated scientific quality ranking.
