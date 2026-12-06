## V1 online assessment prototype

The new entry point is `pipeline_v1.py`. Run from the project root with the existing local framework workbook (38 parent indicators) and optional Ollama/Qwen follow-up.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe pipeline_v1.py --studies ST002773 ST001430 ST002351 --max-llm-calls 2 --out outputs/v1_run.json
```

Only Study IDs change across normal runs. The local framework snapshot is expected at inputs/framework_sheet2_snapshot.xlsx (or pass --framework). The public repository intentionally excludes the private workbook, rules files, references, and reports. No user download of study materials is required. The program reads Workbench study metadata and factors in memory, checks study identity, discards individual factor rows, and reports aggregate counts. It does not retrieve original raw spectra, abundance matrices, or participant-level reports.

Binary states: yes = provisional criterion explicitly evidenced, no = explicit negative evidence, unknown = not determined, not a failure. The rubric separates documentation, use-case fitness, and quality/validation; do not combine these into a single scientific quality grade. The current quality calculation can verify only sample/mapping field completeness when the denominator reconciles. Actual file availability, QC performance, calibration, harmonization and other quality checks remain unknown pending data or approved thresholds. The documentation checks rely on provisional field-specific patterns, not expert-validated criteria. A repository license label is not legal clearance to reuse data.

Unknown documentation triggers one bounded Europe PMC search for the repository-linked DOI or title, plus up to the specified number of local Qwen calls per study. Related publication or model candidates remain review-required and are not automatically added to the score. Network failures are logged. Full candidate evidence, source URLs, access hashes, scope and scoring bounds are saved in JSON; Excel has Summary, Atomic checks, 38 indicators, Follow-up evidence and Factor audit sheets. The report is not an independent scientific validation.

```powershell
.\.venv\Scripts\python.exe benchmark_v1.py --report outputs/v1_run.json --reference benchmark/v1_workbench_reference.json --out outputs/v1_reference_review_new.json
```

The reference used in local development checks selected observed facts and unknown states; it is not a holdout benchmark or model accuracy estimate. Use new studies and an independently annotated reference before reporting performance or ranking cohorts. Keep private references out of Git.
