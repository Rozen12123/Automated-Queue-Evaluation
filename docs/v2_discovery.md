# AutoResearch V2 — cross-repository discovery preview

V1 is frozen at the v1.0.0 tag and release. The V2 dashboard is separate:
```powershell
.\.venv\Scripts\python.exe v2_dashboard.py
```
or double-click start_v2.bat. Default URL http://127.0.0.1:8766/.

The current local framework is inputs/framework_sheet2_snapshot.xlsx.
It contains the 38 original Sheet2 indicators and remains private.
The source repository alone does not contain the workbook.

Example:
```powershell
.\.venv\Scripts\python.exe v2_pipeline.py --query "plasma metabolomics" --limit 2 --ids ST001430 ST000763 EGAD00001007724 --out outputs/v2_new_run.json
```

## Search and verification coverage

Eight bounded discovery adapters: Metabolomics Workbench title search,
EBI Search for MetaboLights, GNPS/MassIVE native catalog, OmicsDI metabolomics
index, EGA through OmicsDI, NCBI dbGaP study search, DataCite dataset DOI search,
and BioStudies. Index and native repository records are separately identified.
DataCite can discover Zenodo/Figshare/Dryad, but only the Zenodo record
and file-list adapter is implemented in this version.

The program deduplicates exact canonical accession/DOI only. Related DOI
versions are recorded, not silently merged. An accession is not equivalent
to a unique human cohort. Search is lexical and bounded, not exhaustive;
some index results contain no usable experimental datasets.

Native metadata verification is implemented for Workbench, MetaboLights
(allowlisted ISA fields and bounded sample metadata table aggregates),
EGA and Zenodo. GNPS native catalog and file listing probe, and dbGaP study
catalog metadata, do not establish access to spectra or individual-level data.
File listing failures are recorded. No original spectra or participant
sample tables are saved. The processed measurement table audit is currently
Workbench-specific. Controlled-access records require authorization.

## Evaluation and reporting

The original 38 labels are retained. Each indicator has a provisional
availability question, independent of a scientific quality threshold:
1 verified reported availability under the defined condition;
0 explicitly absent; Unknown insufficient evidence; N/A nonapplicable.
Only specific explicit acquisition negatives and non-MS N/A rules are
currently implemented; most unresolved indicators remain Unknown.
G1–G4 await agreed cross-cohort standards. The optional absolute concentration
gate can reject confirmed relative-only units; positive calibration verification
is not automated. Do not treat the known-only rate as a quality rank.
The report includes criterion, evidence and scope, source audit, and local
HTML/CSV/JSON/XLSX exports. The dashboard offers a query form, configurable
requirements, source progress, and result history; report tabs expose a
summary, filterable dataset inventory, matrix and individual evidence.

Official API references:
- https://www.metabolomicsworkbench.org/data/mw_rest.php
- https://www.ebi.ac.uk/metabolights/
- https://wang-bioinformatics-lab.github.io/GNPS2_Documentation/api/
- https://www.omicsdi.org/help/api
- https://ega-archive.org/discovery/metadata/public-metadata-api/
- https://www.ncbi.nlm.nih.gov/gap/
- https://support.datacite.org/docs/api
- https://www.ebi.ac.uk/biostudies/

## Verified local test

Query plasma metabolomics, limit two per source and three known controls:
eight source responses, fourteen discovered records plus three controls,
17 records after exact-ID deduplication; 13 original repository metadata
checks, 6 pass / 1 fail / 10 review. 646 original-indicator cells, 76 ones
and 570 unknowns; two datasets had verified numeric measurement tables.
All 39 automated tests passed. The real report was opened through HTTP,
and the Edge headless browser test confirmed report filters and matrix-to-detail
navigation. Web form submission has not yet been independently exercised.
Local reports and input workbooks are excluded from Git.
