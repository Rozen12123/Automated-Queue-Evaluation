# V1.5 — basic information presence

The V1 default initial screening no longer tests the intended research scope.
It passes only when three repository metadata attributes are recognized:
study object/species, sample matrix (sample type or sample source), and
detection platform (analysis_type). Each is 1 if a non-placeholder value
with source evidence is found, otherwise 0. 3/3 passes; fewer than 3/3 means
not passed in this run, not scientific unsuitability. This does not require
human, blood, LC-MS, a particular measurement scale, or all 38 indicators.
Raw file access, numerical table readability and scientific quality remain
separate and are not inferred. The existing 38-indicator binary matrix and
accession-linked paper enrichment are preserved. V2 search-scope criteria
are unchanged. Legacy V1 scope gates are retained only for audit in JSON.
The three fields are a provisional definition of basic information, not a
scientific minimum for downstream analysis. Metadata lookup failure can
cause 0. The default V1 dashboard includes the new basic screening results.
