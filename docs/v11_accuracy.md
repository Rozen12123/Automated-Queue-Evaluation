# V1.1 accuracy optimization

This iteration preserves 38 parent indicators and 65 provisional atomic checks.
It does not establish validated quality weights or thresholds.

- Prose matches now have a conservative local context guard for negation and
  hypothetical language. Rejected matches are retained in JSON. This is not
  full semantic entailment. Geographic rules no longer hard-code the original
  demonstration locations; normalized peak area is recognized as a relative scale.
- Supplemental research searches for the Study ID in Europe PMC, then NCBI PMC
  if needed. It retrieves at most two candidate XML articles and requires an
  accession mention in article prose about availability/deposition. Exact
  title/DOI search remains a fallback. Full-text methods and local Qwen outputs
  are review candidates only, not automatically scored.
- Per study, at most two verified analysis IDs are queried for processed
  tabular data, capped at 8 MB per response with a 12-second socket timeout.
  The server reads these tables and factors in memory; only aggregate statistics
  are saved. A valid sample-row table must contain Samples, Class, unique feature
  columns and unique sample IDs matching factor metadata (subset flagged).
  Missing tokens and zero are counted separately. Unrecognized numeric tokens,
  incomplete or incompatible tables and size/connection errors are not silently
  converted to numbers. QC RSD is descriptive, uses sample standard deviation,
  positive mean, nonnegative values and at least three explicitly pooled-QC
  observations per feature. No universal QC acceptance criterion is invented.
- A new Processed matrix audit Excel sheet and corresponding dashboard panel
  show computed metrics and source hyperlinks; unknown quality checks remain
  unscored. Existing V1.0 reports are still viewable.

The QC approach is informed by mQACC reporting recommendations (not a
validated rubric or universal threshold):
https://doi.org/10.1007/s11306-022-01926-3
https://www.nist.gov/publications/establishing-framework-best-practices-quality-assurance-and-quality-control-untargeted

Run:
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe pipeline_v1.py --studies ST002331 ST000763 ST002081 --max-llm-calls 2 --out outputs/v11_new_run.json
.\.venv\Scripts\python.exe dashboard_report.py outputs/v11_new_run.json
```

The new cases include pediatric plasma LC-MS, a scleroderma PAH discovery study
and a direct-infusion lipidomics study as a negative eligibility control. The
reference file used locally has small pre-run checks on repository facts and
gates; it is not a blinded expert benchmark. Reports and references remain local.
A gate failure is displayed; the program still evaluates the deposited study
for diagnostic purposes and does not rank it as an eligible cohort.
