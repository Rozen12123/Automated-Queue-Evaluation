# Binary indicator presence screening (V1.3 / V2.3)

The default screening routes now share presence.py. The 38 original IDs,
names and A-H dimensions are unchanged. Each indicator is 1 if at least one
relevant piece of information is retrieved and matched, otherwise 0. Partial
information counts; this is not a criterion-compliance or quality score.
A zero means not found in this run, including access/parse failure, explicit
absence or inapplicability; JSON preserves zero_reason and evidence. No zero
is evidence of scientific failure. Distinct human/blood/LC-MS eligibility
gates remain unchanged and do not depend on the presence counts.

Reported facts (including QC-specific MS/MS) are not verified spectra.
Relative peak area counts for E4; a zero-valued measured missingness metric
counts for D5. G checks availability of comparison inputs only (population,
matrix/timing, chemical identification, measurement scale, bridging, geography),
not actual cross-cohort comparability. No scientific thresholds or rankings.

Both exports contain a wide numeric 1-0 matrix and per-dimension counts,
plus individual indicators/evidence. The old V1.0.0 release and original
ZIP remain intact; legacy V1 detailed evaluation remains optional and separate.
No model calls are made by the default modes. Public code only, no private
workbook or reports committed.

Validation: 55 unit tests passed (6 new); V1 six records, 228 binary cells
(104 ones, 124 zeros), 5 pass/1 fail. V2 11 records, 418 binary cells
(92 ones, 326 zeros), 4 pass/2 fail/5 review, 8/8 source responses. Counts
reflect the limited live retrieval, not independent expert benchmark accuracy.
