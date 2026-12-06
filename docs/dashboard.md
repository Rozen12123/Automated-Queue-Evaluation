## Local visual dashboard

Double-click `start_dashboard.bat`, or run:

```powershell
.\.venv\Scripts\python.exe dashboard.py
```

Open http://127.0.0.1:8765/ on the Windows computer. Enter 1–10 Workbench
Study IDs, select the number of local Qwen follow-up calls, and start a run.
The UI displays progress by completed study, live subprocess logs, and the
generated report link. Historical V1 reports appear on the home page. The
service is loopback-only and uses the existing local framework workbook;
it is not a public website. Keep the terminal open; Ctrl+C stops the server.

Each report includes cohort comparison, eight-dimension evidence-state bars,
the 38 parent indicators, filterable atomic checks, expandable source quotes
and clickable evidence URLs, factor audit and follow-up logs. HTML and CSV
are generated in addition to the original JSON and Excel. HTML also works
as a standalone local file; keep all four files together for export links.

To render a previous V1 JSON without re-running the study:

```powershell
.\.venv\Scripts\python.exe dashboard_report.py outputs/v1_online_verified.json
```

The UI does not change the scientific rubric. Unknown remains unscored;
documentation and actual quality are distinct. Reports remain in ignored
outputs/ and are not uploaded to GitHub.
