# V1.4 — binary information screening with accession-linked literature

Default V1 screening checks the original 38 indicators for any corresponding
information, 1 found / 0 not found in this run. It does not require scientific
quality, complete documentation, or study suitability. A 0 is not proof that
the information does not exist. Separate human/blood/LC-MS eligibility labels
do not prevent reporting all 38 indicators.

In addition to Workbench REST/HTML, V1.4 retrieves bounded PMC full text via
Europe PMC/NCBI accession search. It requires an explicit repository accession
in article data-availability prose and matches section-specific information.
Transcriptomic/epigenomic-only sections are excluded from the LC-MS assessment.
Paper evidence is labeled as reported, not as actually retrieved raw spectra.
The article scope is retained; conflicting repository and publication details
are not automatically reconciled. This is lexical extraction, not expert review.
Supplementary attachments and raw files are not yet automatically analyzed.
D3 accepts a reported precision calculation method, D4 a reported performance
metric, and E5 a reported LOD/LOQ definition or method. These do not certify
actual performance. G only checks availability of comparison inputs.

Regression case ST002151 (doi:10.21228/M8DD7D, PMC9552572):
V1.3 baseline 12/38; V1.4 34/38, 4 zeros (A4, A5, G5, H3).
35 women (17 normotensive, 18 preeclamptic), 344 repository sample records,
344 nonempty raw-file mapping fields, placenta tissue, LC-MS; not blood.
The processed table response did not satisfy the numeric matrix parser.
Repository instrument Agilent 6545 vs article Agilent 6546; column details
also differ (150 mm vs 100 mm). Both are source-specific reported information,
not harmonized. No raw files downloaded. 57 unit tests passed.
The case is a feasibility/regression check, not independent accuracy validation.

Release v1.4.0 is a new tag; v1.0.0 remains immutable. Local ZIP includes the
private original framework and local case report; public GitHub source excludes
these files. V2's default binary assessment is unchanged.
