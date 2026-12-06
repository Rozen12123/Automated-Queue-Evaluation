# V2.1 — dimension-specific availability evaluation

The original Sheet2 framework and order are retained. V2.1 adds an A–H
coverage matrix and per-dataset dimension detail in the report, with a new
"A-H dimensions" Excel sheet. The overview no longer ranks datasets by an
overall indicator coverage score. Click a dimension cell to expand the
corresponding indicators and their evidence.

Each indicator is a provisional operational availability question, not a
validated scientific quality verdict. 1 and 0 require supporting evidence;
Unknown means insufficient/conflicting evidence; N/A is for known
nonapplicability, not missing information. The per-dimension coverage is
(1 + 0) / (total - N/A), with G deferred and no numeric coverage. All six G
indicators remain Unknown pending the reference cohorts and agreed integration
criteria; existing descriptive evidence is retained. No overall quality
ranking is produced. The JSON retains aggregate counts/rates for backward
compatibility, not for a ranking decision.

Important safeguards: A3 separates participants from sample records and
does not assess power; C4/C5 distinguish acquisition descriptions from
actual spectra, and scoped negative evidence from study-wide absence.
C2/C3/C4/C5 applicability is checked for clearly documented NMR and C2
for direct infusion in the present LC-MS use case. D3/D5 require reported
or computed actual statistics, not feature-removal thresholds. E4 is a
measurement scale check, not calibration validation. F1 requires a
successfully read sample metadata or processed-data resource plus a
reported use-condition label, not proof of raw-file access or permission.
No raw spectra downloaded.

Reference guidance (not a validation of the 38-item rubric):
- mQACC reporting recommendations: https://doi.org/10.1007/s11306-022-01926-3
- MSI chemical-analysis reporting: https://doi.org/10.1007/s11306-007-0082-2

## Reproduce
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe v2_pipeline.py --query "plasma metabolomics" --limit 1 --ids ST001430 MTBLS15323 MTBLS1 ST002081 ST000763 --out outputs/v2_dimension_new.json
```

Local test: 46 automated tests passed; eight source responses, eleven
records after accession deduplication, 4 pass / 2 fail / 5 review, 418
indicator records, 88 dimension summaries, 43.15 seconds. 28 targeted
indicator checks and five eligibility checks matched reference values
written before the run, from freshly inspected native metadata. This is a
small development reference test, not a blinded or representative expert
benchmark. Actual Edge report interaction test and local HTTP job
submission-to-report integration test passed. Local test data, workbook and
reports remain outside Git.

Further work: stronger semantic evidence review, broader negative and
applicability rules, independent expert benchmark by dimension,
cross-database measurement-table parsing, and agreed scientific quality
thresholds. Keyword rules remain conservative and incomplete.
