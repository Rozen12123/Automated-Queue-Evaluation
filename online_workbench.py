"""Online metadata screening, not validated scientific quality scoring.

Fetch only public study metadata in memory. No raw files, no result matrices.
"""
import argparse
import json
import re
import time
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

BASE = "https://www.metabolomicsworkbench.org"
DEMOS = ["ST002773", "ST001430", "ST002351"]
MAX_BYTES = 8_000_000
RUBRIC = "online-screening-v0.1"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "CohortAssessment/0.1"})
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Metadata response exceeded size limit")
    return raw.decode("utf-8", errors="replace")


class Rows(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.row, self.cell = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []
        elif tag == "br" and self.cell is not None:
            self.cell.append(" ")

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if len(self.row) >= 2:
                self.rows.append(self.row)
            self.row = self.cell = None


def parse_fields(html):
    p = Rows()
    p.feed(html)
    wanted = {"study id", "study summary", "collection summary", "sample type",
              "sampleprep summary", "ms comments", "raw data available",
              "raw data file type(s)", "flow gradient", "chromatography summary",
              "collision energy", "fragmentation method", "total subjects",
              "storage conditions"}
    fields = {}
    for row in p.rows:
        for cell in row[1:]:
            if re.fullmatch(r"pooledqa\s*qc|pooled\s*qc|study pool|pooled quality control",cell,re.I):
                fields.setdefault("sample factor qc label",[]).append(cell)
        key = row[0].strip().rstrip(":").lower()
        if key in wanted:
            fields.setdefault(key, []).extend(s for s in row[1:] if s)
    return fields


def analyse(sid, fetcher=fetch):
    if not re.fullmatch(r"ST\d{6}", sid):
        raise ValueError("Expected ST followed by six digits")
    rest = BASE + "/rest/study/study_id/" + sid + "/"
    page = BASE + "/data/DRCCMetadata.php?Mode=Study&StudyID=" + sid
    errors = {}
    payload = {}
    for ep in ("summary", "analysis", "source"):
        try:
            value = json.loads(fetcher(rest + ep))
            if not isinstance(value, dict):
                raise ValueError("Unexpected API shape")
            payload[ep] = value
        except (OSError, ValueError) as exc:
            errors[ep] = type(exc).__name__
    summary = payload.get("summary", {})
    if summary.get("study_id") != sid:
        errors["summary"] = "study_id_not_verified"
        summary = {}
    src = payload.get("source", {})
    if src.get("Study ID") != sid:
        errors["source"] = "study_id_not_verified"
        src = {}
    analysis_payload = payload.get("analysis", {})
    analysis_rows = [analysis_payload] if analysis_payload.get("study_id") else list(analysis_payload.values())
    analyses = [a for a in analysis_rows if isinstance(a, dict) and a.get("study_id") == sid]
    if not analyses:
        errors["analysis"] = "no_verified_analysis"
    try:
        f = parse_fields(fetcher(page))
        if sid not in f.get("study id", []):
            raise ValueError("Page study ID not verified")
    except (OSError, ValueError) as exc:
        errors["metadata_page"] = type(exc).__name__
        f = {}
    def api(ep, key, val):
        return {"url": rest + ep, "field": key, "value": val}
    def ev(key, val):
        return {"url": page, "field": key, "value": val}
    def first(key):
        return next(iter(f.get(key, [])), "")
    def match(keys, pattern):
        for key in keys:
            for value in f.get(key, []):
                m = re.search(pattern, value, re.I)
                if m:
                    # Evidence is an exact excerpt from the parsed field.
                    start = max(0, m.start() - 90)
                    end = min(len(value), m.end() + 150)
                    return ev(key, value[start:end])
        return None
    def gate(val, target, ep, key):
        if not val:
            return {"status":"unknown","evidence":None}
        return {"status":"pass" if target(val.casefold()) else "fail",
                "evidence":api(ep,key,val)}
    gates = {
        "human": gate(summary.get("species",""), lambda v: v in ("homo sapiens","human"), "summary","species"),
        "blood": gate(src.get("Sample source",""), lambda v: any(w in v for w in ("blood","plasma","serum")), "source","Sample source"),
        "lcms": gate(summary.get("analysis_type",""), lambda v: "lc-ms" in v or "lcms" in v, "summary","analysis_type")
    }
    rows = []
    def add(ident, name, score, reason, evidence=()):
        rows.append({"id":ident,"criterion":name,"score":score,"maximum":2,
                     "status": "unknown" if score is None else ("met" if score==2 else "partial" if score==1 else "not_met"),
                     "reason":reason,"evidence":list(evidence)})
    names = [a.get("ms_instrument_name","") for a in analyses]
    add("C1","Instrument documentation",2 if names and all(names) else (1 if any(names) else None),
        "Reported instrument models; not performance validation.",
        [api("analysis",a.get("analysis_id",""),a.get("ms_instrument_name")) for a in analyses if a.get("ms_instrument_name")])
    columns = [a.get("column_name","") for a in analyses]
    gradient = match(["flow gradient","chromatography summary"],r"gradient|flow rate")
    add("C2","Chromatography documentation",2 if columns and all(columns) and gradient else (1 if any(columns) or gradient else None),
        "Column and gradient reported; no chromatographic comparability test.",
        [api("analysis",a.get("analysis_id",""),a.get("column_name")) for a in analyses if a.get("column_name")]+([gradient] if gradient else []))
    tandem = match(["ms comments"],r"\bMS/MS\b|\bMS2\b|tandem mass spectrom")
    frag = first("fragmentation method")
    ce = first("collision energy")
    if tandem:
        add("C5","MS2 evidence",1,"MS/MS mentioned; sample-level scope and actual scans require verification.",[tandem])
    elif frag and ce:
        add("C5","MS2 evidence",1,"Fragmentation settings reported; not proof of observed MS2 scans.",[ev("fragmentation method",frag),ev("collision energy",ce)])
    else:
        add("C5","MS2 evidence",None,"No explicit MS2 evidence found; not proven absent.")
    qc = match(["sampleprep summary","ms comments"],r"\bQC\b|quality control|study pool")
    pool = match(["sampleprep summary","ms comments"],r"study pool|pooled|sample pool")
    cadence = match(["sampleprep summary","ms comments"],r"(?:QC|quality control).{0,85}(?:every|after each|after)\s+\d+\s+(?:study\s+)?(?:samples|injections|runs)|(?:every|after)\s+\d+\s+(?:study\s+)?(?:samples|injections|runs).{0,65}(?:QC|quality control)")
    label = first("sample factor qc label")
    label_ev = ev("sample factor qc label",label) if label else None
    add("D1","QC design documentation",2 if pool and cadence else (1 if qc or pool or label_ev else None),
        "QC pool and injection cadence are evidence of design, not QC performance.",
        [x for x in (pool or qc,cadence,label_ev) if x])
    blank = match(["sampleprep summary","ms comments"],r"\bblank(?:s| runs| samples)?\b")
    blank_rule = match(["ms comments"],r"blank runs.{0,200}|noise threshold.{0,200}blank")
    add("D2","Blank controls and handling",2 if blank_rule else (1 if blank else None),
        "Blank handling described; contamination results not independently checked.",
        [x for x in (blank,blank_rule) if x])
    add("D3","Measured analytical precision",None,
        "Requires quantitative QC performance and validated thresholds; not assessed by this metadata-only scorer.")
    correction = match(["ms comments"],r"batch corrected|batch correction|COMBAT|correct for sensitivity differences")
    exclusion = match(["ms comments"],r"remov(?:e|ed|ing).{0,100}(?:missing|less than)|exclud(?:e|ed|ing)|outlier")
    add("D6","Correction and exclusion documentation",2 if correction and exclusion else (1 if correction or exclusion else None),
        "Reported processing steps only, not proof of successful correction.",[x for x in (correction,exclusion) if x])
    units = [str(a.get("units") or "") for a in analyses]
    relative = units and all(re.search(r"peak (?:area|intensity)|normalized intensity|relative",u,re.I) for u in units)
    # A concentration unit alone cannot establish calibrated absolute quantification.
    add("E4","Absolute concentration suitability",0 if relative else None,
        "Relative abundance does not directly support absolute concentration mapping." if relative else "Absolute calibration not established.",
        [api("analysis",a.get("analysis_id",""),a.get("units")) for a in analyses if a.get("units")])
    raw = first("raw data available")
    fmt = first("raw data file type(s)")
    add("F1","Raw data discoverability/access",1 if raw.lower()=="yes" else (0 if raw.lower()=="no" else None),
        "Repository lists raw files; file retrieval and reuse permission not verified." if raw.lower()=="yes" else "Raw file listing not confirmed as available.",
        [ev("raw data available",raw)] + ([ev("raw data file type(s)",fmt)] if fmt else []) if raw else [])
    known = [r for r in rows if r["score"] is not None]
    total = sum(r["score"] for r in known)
    maximum = 2*len(rows)
    missing = 2*(len(rows)-len(known))
    return {"study_id":sid,"title":summary.get("study_title"),"url":page,
            "repository_sample_count":summary.get("number_of_samples"),
            "reported_subject_count":first("total subjects") or None,
            "license_label":summary.get("license"),"gates":gates,
            "criteria":rows,"score":{"points":total,"max_points":maximum,
                "coverage_percent":round(100*len(known)/len(rows),1),
                "known_only_percent":round(100*total/(2*len(known)),1) if known else None,
                "lower_bound_percent":round(100*total/maximum,1),
                "upper_bound_percent":round(100*(total+missing)/maximum,1)},
            "errors":errors,"raw_files_downloaded":0}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--studies",nargs="+",default=DEMOS)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if a.out.exists():
        p.error("Use a new output path")
    start=time.monotonic()
    studies=[]
    for sid in a.studies:
        result=analyse(sid)
        studies.append(result)
        print(sid,result["score"],result["errors"],flush=True)
    report={"rubric_version":RUBRIC,"created_at":datetime.now(timezone.utc).isoformat(),
            "elapsed_seconds":round(time.monotonic()-start,3),"studies":studies,
            "limitations":["Exploratory equal-weight screening, not validated cohort quality score.",
              "Unknown criteria are represented by a score interval, not failure.",
              "No original MS files, participant records or abundance matrices downloaded.",
              "No LLM used for deterministic screening. No automatic cross-cohort ranking.",
              "Public listing is not verification of actual file access or reuse rights."]}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open("x",encoding="utf-8") as f:
        json.dump(report,f,ensure_ascii=False,indent=2)
    print("Saved",a.out)


if __name__=="__main__":
    main()
