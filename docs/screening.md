# V1.2 availability-first screening

The default local dashboard mode is now **screening**, not quality evaluation.
Enter up to ten Workbench Study IDs and run. The previous detailed V1.1
evaluation remains selectable.

```powershell
.\.venv\Scripts\python.exe screening.py --studies ST002773 ST001430 ST002351 ST002331 ST000763 ST002081 --out outputs/screen_new.json
```

Add --metadata-only to skip numeric table probes when running the CLI.
Screening does not invoke the LLM. It checks public repository metadata,
sample/factor fields, and up to two processed data tables per study using
the existing bounded matrix audit. It exports only aggregated information.

Output:
- HTML: filterable dataset inventory, resource comparison matrix, study and
  evidence hyperlinks, processing capabilities and blockers.
- CSV: one row per dataset, including source URL and processing readiness.
- XLSX: Screening, Resources and Processing sheets with clickable source links.
- JSON: full structured resources, scoped evidence, checks and logs.

The default eligibility screen is human / blood / LC-MS. It is a provisional
use-case filter, not a scientific quality criterion. Resource states separate
reported, verified, explicitly absent, unknown and not applicable. A raw-data
listing is not verified file access, a method statement is not a raw spectrum,
and a missing numeric response is not proof that data do not exist. Readiness
describes what the current implementation can process. Absolute concentration
mapping is not established by a concentration unit alone. No quality ranking
is produced. Only supplied Study IDs are screened; discovery across the whole
repository is not implemented.

Existing detailed evaluation is available in the dashboard mode selector.
The report files remain local and ignored by Git.
