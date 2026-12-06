# V2.2 — scoped evidence and progressive-disclosure reports

V1 release v1.0.0 is unchanged. Run start_v2.bat / v2_dashboard.py on port 8766.
The original 38 Sheet2 indicators and eight dimensions are retained.

## Evidence methodology

- Explicit linked Workbench-to-GNPS deposit discovery via OmicsDI; require
  matching accession and title references plus matching description sentences
  in native MassIVE record before using linked sample facts. This is a
  specific adapter, not general cohort identity resolution.
- Repository-declared publication DOI lookup via Europe PMC, with exact DOI
  match and bounded PMC XML. Article paragraphs remain paper-level candidate
  evidence, never automatically mapped into assay metadata or awarded points.
- Tightened A2 concrete population/eligibility conditions; A3 group counts
  are reported information, not sample size adequacy or confirmed total.
- B3 requires storage and processing evidence, not incubation temperature.
  C2 requires same named analysis/protocol or explicit single chromatography
  description; C6 needs an actual sequence record. D4 requires drift monitoring,
  not one-time calibration; F3 requires a named processing tool and step.
- C5 identifies QC-sample scope; this is a report of acquisition, not verified
  research-sample MS2. E4 recognizes spelled-out concentration units, without
  certifying absolute calibration.
- G remains deferred; no scientific quality score or overall cohort ranking.
  Rules are conservative heuristics, not a validated expert rubric.
- The three default gates remain human, blood, LC-MS. Passing does not imply a
  population cohort design or eligibility for a particular exposure map.
- Source outages and bounded requests can produce missing evidence. No raw
  spectra are downloaded, no participant tables saved. Other repositories
  still lack full matrix adapters. Literature and cross-deposit matching are
  not exhaustive. Model semantic adjudication is not yet implemented.

## Reports

Home: four-column inventory, compact interactive screening chart, source audit
collapsed. Comparison: one dimension visible at a time. Detail: per-study
resource inventory, eight dimension tabs, individually expandable indicators,
related publications/deposits and numerical audit. Exports include all retained
indicator evidence rows and a dedicated numeric audit sheet. Old reports remain
available. Source links remain clickable.

## Reproduce

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe v2_pipeline.py --query "plasma metabolomics" --limit 1 --ids ST001430 MTBLS15323 MTBLS1 ST002081 ST000763 --out outputs/v2_new_evidence.json
```

Local validation: 49 automated tests passed, including six earlier false-positive
patterns and positive/cross-link controls. Same 11 candidate IDs as the V2.1
development run; all eight sources responded, 5 pass/2 fail/4 review, 418 indicator
results (61 ones, 352 Unknown, 5 N/A), 51.4 seconds. Differences include
re-fetched metadata, so not all changes are causal rule effects. ST000763 linked
to native MSV000082744; ST001430 DOI yielded full text with 17 selected paragraphs.
MTBLS15323 B3 reverted to Unknown because incubation is not storage evidence.
These are development regression cases, not a blinded independent benchmark.
Local outputs and framework workbook are excluded from public Git.
