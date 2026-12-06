"""Workbench online evaluation V1 prototype: binary evidence checks and bounded follow-up.

No raw files or full abundance matrices are downloaded. Scores are preliminary
screening metrics, not scientific quality grades. Qwen candidates never auto-score.
"""
import argparse
import hashlib
import json
import re
import time
import urllib.parse
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from online_workbench import BASE, DEMOS, Rows, fetch
from research import MODEL, extract, verify, read_framework
from v1_rules import RULES
from accuracy_v11 import guard_positive, linked_literature, audit_matrices

VERSION = "v1.1-online-prototype"
ALLOWED = {k for _,_,_,fields,_,_ in RULES for k in fields.split("|") if k}
ALLOWED |= {"study id","study title","publications","total subjects","raw data file type(s)","study comments","project title","study summary","collection summary","sampleprep summary","ms comments","chromatography summary","flow gradient","storage conditions","collision energy","fragmentation method"}
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
PLACEHOLDER = {"","-","na","n/a","none","not available","unknown","not reported","not applicable","no comment","no comments","unspecified"}


def norm(s):
    return re.sub(r"[^a-z0-9]+"," ",str(s).lower()).strip()


def collect(sid, fetcher=fetch):
    if not re.fullmatch(r"ST\d{6}",sid):
        raise ValueError("Invalid Study ID")
    rest = BASE + "/rest/study/study_id/" + sid + "/"
    page = BASE + "/data/DRCCMetadata.php?Mode=Study&StudyID=" + sid
    urls = {ep:rest+ep for ep in ("summary","source","analysis")}
    urls["metadata"] = page
    records, logs, payload = [], [], {}
    def one(kv):
        k,u=kv
        start=time.monotonic()
        try:
            text=fetcher(u)
            return k,text,{"url":u,"status":"ok","bytes":len(text.encode("utf8")),"sha256":hashlib.sha256(text.encode("utf8")).hexdigest(),"seconds":round(time.monotonic()-start,3)}
        except (OSError,ValueError) as e:
            return k,None,{"url":u,"status":"error","error":type(e).__name__,"seconds":round(time.monotonic()-start,3)}
    def add(field,value,url,scope=None):
        if isinstance(value,(str,int,float)) and str(value).strip().lower() not in PLACEHOLDER:
            records.append({"field":field,"text":str(value).strip(),"url":url,"scope":scope})
    with ThreadPoolExecutor(max_workers=4) as pool:
        for k,raw,log in pool.map(one,urls.items()):
            logs.append(log)
            if raw is None: continue
            try:
                if k=="metadata":
                    parser=Rows(); parser.feed(raw)
                    fields=[(r[0].strip().rstrip(":").lower(),r[1:]) for r in parser.rows if len(r)>=2]
                    if not any(key=="study id" and sid in vals for key,vals in fields):
                        raise ValueError("Unverified metadata identity")
                    for key,vals in fields:
                        if key in ALLOWED:
                            for val in vals: add(key,val,urls[k])
                else:
                    data=json.loads(raw)
                    if not isinstance(data,dict): raise ValueError("Unexpected response")
                    if k=="summary":
                        if data.get("study_id")!=sid: raise ValueError("Study identity mismatch")
                        payload[k]=data
                        for field in ("study_title","species","analysis_type","license","number_of_samples"):
                            add(field,data.get(field),urls[k])
                    elif k=="source":
                        if data.get("Study ID")!=sid: raise ValueError("Study identity mismatch")
                        add("sample source",data.get("Sample source"),urls[k])
                    else:
                        analyses=[data] if data.get("study_id") else list(data.values())
                        valid=[x for x in analyses if isinstance(x,dict) and x.get("study_id")==sid]
                        if not valid: raise ValueError("No verified analysis")
                        for a in valid:
                            for field in ("ms_instrument_name","column_name","ion_mode","units"):
                                add(field,a.get(field),urls[k],a.get("analysis_id"))
            except (ValueError,TypeError,KeyError) as e:
                log.update(status="error",error=type(e).__name__)
    # Keep only study-level fields, not sample identifiers or result tables.
    unique={}
    for r in records:
        unique[(r["field"],r["text"],r["url"],r["scope"])]=r
    return list(unique.values()),logs,payload.get("summary",{})



def audit_factors(sid,expected,fetcher=fetch):
    """Aggregate repository factor rows in memory; never export participant rows."""
    url=BASE+"/rest/study/study_id/"+sid+"/factors"
    start=time.monotonic()
    try:
        raw=fetcher(url)
        data=json.loads(raw)
        if not isinstance(data,dict): raise ValueError("Unexpected factors shape")
        rr=[data] if data.get("study_id") else list(data.values())
        if not rr or any(not isinstance(r,dict) or r.get("study_id")!=sid for r in rr):
            raise ValueError("Factor study identity or rows not verified")
        def present(x):return isinstance(x,str) and x.strip().lower() not in PLACEHOLDER
        ids=[r.get("mb_sample_id") for r in rr if present(r.get("mb_sample_id"))]
        local=[r.get("local_sample_id") for r in rr if present(r.get("local_sample_id"))]
        mapped=sum(present(r.get("raw_data")) for r in rr)
        qc=sum(bool(re.search(r"(?:^|[|])\s*(?:Subject_ID|Sample Type):\s*(?:PooledQAQC|Pooled QC|Study Pool|QC Study Pool)(?:\s*[|]|\s*$)",
                             str(r.get("factors","")),re.I)) for r in rr)
        expected_count=int(expected) if str(expected).isdigit() else None
        counts={"rows":len(rr),"expected_repository_sample_count":expected_count,
                "nonempty_repository_ids":len(ids),"unique_repository_ids":len(set(ids)),
                "nonempty_local_ids":len(local),"unique_local_ids":len(set(local)),
                "nonempty_raw_mapping_fields":mapped,"explicit_pooled_qc_labels":qc}
        # Require denominator reconciliation before a completeness judgment.
        status="unknown"
        if expected_count==len(rr):
            status="yes" if len(ids)==len(set(ids))==len(local)==len(set(local))==mapped==len(rr) else "no"
        return {"url":url,"status":"ok","counts":counts,"mapping_status":status,
                "sha256":hashlib.sha256(raw.encode("utf8")).hexdigest(),
                "seconds":round(time.monotonic()-start,3),
                "scope":"Returned metadata fields only; not actual raw-file access or linkage accuracy"}
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:
        return {"url":url,"status":"error","error":type(e).__name__,"mapping_status":"unknown",
                "seconds":round(time.monotonic()-start,3)}


def evaluate(records):
    rows=[]
    for ident,kind,criterion,fields,pos,neg in RULES:
        ev_yes=[]; ev_no=[]; rejected=[]
        for rec in records:
            if rec["field"] not in fields.split("|"): continue
            for pattern,store in ((pos,ev_yes),(neg,ev_no)):
                if not pattern: continue
                for m in re.finditer(pattern,rec["text"],re.I):
                    guard=guard_positive(rec["field"],rec["text"],m,ident) if store is ev_yes else None
                    if guard:
                        rejected.append({"url":rec["url"],"field":rec["field"],"match":m.group(0)[:200],"reason":guard})
                        continue
                    start=max(0,m.start()-90); end=min(len(rec["text"]),m.end()+130)
                    store.append({"url":rec["url"],"field":rec["field"],"scope":rec["scope"],
                                  "quote":rec["text"][start:end],"match":m.group(0),
                                  "char_start":start,"char_end":end})
        status="unknown"; reason="No qualifying explicit evidence in accessed sources"
        if ev_yes and ev_no: reason="Conflicting evidence; review required"
        elif ev_yes: status="yes"; reason="Explicit evidence matches provisional rule"
        elif ev_no: status="no"; reason="Explicit evidence matches negative rule"
        elif not fields: reason="Requires raw data, comparison, permission test or approved scientific threshold"
        # Never mark absolute suitability negative from mixed units; unknown if mixed.
        if rejected and status=="unknown": reason="Context guard rejected ambiguous or negated evidence; review required"
        if ident=="E4.2" and ev_no:
            units=[r["text"] for r in records if r["field"]=="units"]
            if not all(re.search(neg,u,re.I) for u in units):
                status="unknown";reason="Mixed or unrecognized measurement scales"
        rows.append({"id":ident,"parent":ident.split(".")[0],"kind":kind,"criterion":criterion,
                     "status":status,"score":1 if status=="yes" else 0 if status=="no" else None,
                     "reason":reason,"evidence":ev_yes+ev_no,"model_candidates":[],"rejected_matches":rejected})
    return rows


def supplement(title,records,fetcher=fetch):
    """One bounded title search; accept only unique exact normalized title matches."""
    if not title: return [],{"status":"skipped","reason":"No verified study title"}
    dois=set()
    for rec in records:
        if rec["field"]=="publications":
            dois.update(d.rstrip(".,;)").lower() for d in re.findall(r"10\.\d{4,9}/[^\s<>]+",rec["text"],re.I))
    linked=next(iter(dois)) if len(dois)==1 else None
    query="DOI:"+linked if linked else 'TITLE:"'+title.replace('"','')+'"'
    url=EPMC+urllib.parse.urlencode({"query":query,"format":"json","resultType":"core","pageSize":5})
    try:
        data=json.loads(fetcher(url))
        hits=data.get("resultList",{}).get("result",[])
        # Repository title typos may be corrected in project title. Exact normalized match only.
        aliases={norm(title)}|{norm(r["text"]) for r in records if r["field"]=="project title"}
        exact=[h for h in hits if h.get("abstractText") and
               ((linked and str(h.get("doi","")).lower()==linked) or
                (not linked and norm(h.get("title","")) in aliases))]
        if len(exact)!=1:
            return [],{"url":url,"status":"no_unique_exact_match","hits":len(hits)}
        h=exact[0]
        text=re.sub(r"<[^>]+>"," ",h["abstractText"])
        text=" ".join(text.split())
        if not text: return [],{"url":url,"status":"no_abstract"}
        # Title matching is not proof of identical deposited sample set; only documentation candidates.
        scope="repository-linked publication abstract; study sample correspondence not verified" if linked else "title-matched publication; sample correspondence unverified"
        return [{"field":"abstract","text":text,"url":url,"scope":scope}],{"url":url,"status":"linked_doi_abstract" if linked else "title_match_candidate","title":h.get("title"),"pmid":h.get("pmid"),"doi":h.get("doi")}
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:
        return [],{"url":url,"status":"error","error":type(e).__name__}


def model_followup(rows,records,model,max_calls):
    """Use local Qwen for unknown documentation; keep quote-verified candidates for review."""
    pending=[r for r in rows if r["kind"]=="documentation" and r["status"]=="unknown"]
    # Prioritize actual MS/QC, then other unresolved documentation.
    pending.sort(key=lambda r:(0 if r["parent"] in ("C5","D1","D3","D4","D5","E2","E3") else 1,r["id"]))
    log=[]
    rules={r[0]:r for r in RULES}
    for offset in range(0,min(len(pending),max_calls*3),3):
        group=pending[offset:offset+3]
        selected=[]
        fields={f for r in group for f in rules[r["id"]][3].split("|") if f}
        # Short bounded excerpts, no sample-level data or external LLM.
        sources=[rec for rec in records if rec["field"] in fields or rec["field"]=="article methods"]
        terms={"C5":r"MS/MS|MS2|tandem|fragmentation|collision energy","D1":r"pooled|quality control|\bQC\b","D3":r"\bRSD\b|\bCV\b|coefficient of variation|precision","D4":r"drift|calibration|stability","D5":r"missing|detected|detection","E2":r"identif|annotation|MSI","E3":r"library|standard|spectral"}
        patterns=[terms.get(r["parent"],r"(?!)") for r in group]
        def relevance(rec):return sum(bool(re.search(p,rec["text"],re.I)) for p in patterns)
        sources.sort(key=relevance,reverse=True)
        pages=[];lookup={}
        remaining=6500
        for i,rec in enumerate(sources,1):
            if remaining<=0:break
            hit=next((m for pattern in patterns if (m:=re.search(pattern,rec["text"],re.I))),None)
            start_at=max(0,hit.start()-450) if hit else 0
            txt=rec["text"][start_at:start_at+min(2000,remaining)]
            if not txt:continue
            pid=f"field{i}"
            pages.append({"source_id":pid,"page":1,"text":txt})
            lookup[pid]=rec
            remaining-=len(txt)
        if not pages: continue
        for r in group:
            selected.append({"id":r["id"],"dimension":r["kind"],"question":r["criterion"],
                             "extraction_rule":"Find an explicitly reported fact answering this check. Only describe evidence, not quality or score. General source settings are not MS2 acquisition. Do not infer missing facts."})
        start=time.monotonic()
        try:
            resp,metrics=extract(selected,pages,model)
            checked=verify(selected,pages,resp)
            for item,r in zip(checked,group):
                if item["extraction_status"]=="reported":
                    e=item["evidence"];rec=lookup[e["source_id"]]
                    r["model_candidates"].append({"value":item["value"],"quote":e["quote"],
                        "url":rec["url"],"field":rec["field"],"scope":rec["scope"],
                        "status":"semantic_review_required"})
            log.append({"ids":[r["id"] for r in group],"status":"ok","metrics":metrics})
        except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:
            log.append({"ids":[r["id"] for r in group],"status":"error","error":type(e).__name__})
        print(" Qwen follow-up", [r["id"] for r in group],log[-1]["status"],round(time.monotonic()-start,2),flush=True)
    return log


def score(rows):
    out={}
    for kind in ("documentation","fitness","quality"):
        group=[r for r in rows if r["kind"]==kind and r["status"]!="na"]
        yes=sum(r["status"]=="yes" for r in group)
        no=sum(r["status"]=="no" for r in group)
        n=len(group); known=yes+no
        pct=lambda x,y:round(100*x/y,1) if y else None
        out[kind]={"yes":yes,"no":no,"unknown":n-known,"total":n,
            "coverage_percent":pct(known,n),"known_only_percent":pct(yes,known),
            "lower_bound_percent":pct(yes,n),"upper_bound_percent":pct(n-no,n)}
    return out


def run(sid,framework,model,max_calls,fetcher=fetch):
    start=time.monotonic()
    records,logs,summary=collect(sid,fetcher)
    factors=audit_factors(sid,summary.get("number_of_samples"),fetcher)
    if factors["status"]=="ok" and factors["counts"]["explicit_pooled_qc_labels"]:
        records.append({"field":"aggregate factor qc labels","text":"PooledQAQC: "+str(factors["counts"]["explicit_pooled_qc_labels"])+" explicitly pooled QC-labeled rows",
                        "url":factors["url"],"scope":"Program-derived aggregate from factor labels, not verbatim text"})
    rows=evaluate(records)
    mapping=next(r for r in rows if r["id"]=="F2.2")
    mapping["status"]=factors["mapping_status"]
    mapping["score"]=1 if mapping["status"]=="yes" else 0 if mapping["status"]=="no" else None
    mapping["reason"]="Compared unique nonempty sample IDs and raw mapping fields with repository sample count; actual file contents not checked."
    if factors["status"]=="ok":
        mapping["evidence"]=[{"url":factors["url"],"field":"aggregate factor audit","quote":json.dumps(factors["counts"]),"scope":factors["scope"]}]
    initial=score(rows)
    # One automatic supplemental search when at least one online-documentation check is unresolved.
    extra=[];follow={"status":"not_needed"}
    if any(r["kind"]=="documentation" and r["status"]=="unknown" for r in rows):
        extra,follow=linked_literature(sid,summary.get("study_title"),records)
        if not extra:
            fallback,fallback_log=supplement(summary.get("study_title"),records,fetcher)
            extra=fallback
            follow["fallback"]=fallback_log
            if fallback:follow["url"]=fallback_log.get("url")
    # A title match is not sample-level identity verification. Keep supplemental matches as candidates.
    if extra:
        # Only use linked publication paragraphs as candidates, never silently score them.
        mapped=[]
        for item in extra:
            if item["field"]=="article methods":
                for f in ("ms comments","sampleprep summary","collection summary","abstract"):
                    mapped.append(dict(item,field=f,publication_candidate=True))
            else:mapped.append(item)
        for orig,new in zip(rows,evaluate(mapped)):
            if orig["status"]=="unknown" and new["status"]!="unknown":
                for e in new["evidence"]:
                    if e.get("scope") and ("article explicitly links" in e["scope"] or e["field"]=="abstract"):
                        candidate=dict(e,status="publication_link_review_required",value=e["match"])
                        if candidate not in orig["model_candidates"]:orig["model_candidates"].append(candidate)
    mlog=model_followup(rows,records+extra,model,max_calls) if max_calls else []
    matrices=audit_matrices(sid,records)
    # Descriptive measurement metrics do not imply approved scientific quality thresholds.
    for ident in ("D3.2","D5.2"):
        row=next(r for r in rows if r["id"]==ident)
        for m in matrices:
            key="qc_median_rsd_percent" if ident=="D3.2" else "missing_percent"
            if m.get("status")=="computed" and m.get(key) is not None:
                row["model_candidates"].append({"value":str(m[key])+"%","url":m["url"],"field":key,
                    "scope":m["scope"],"quote":json.dumps({k:v for k,v in m.items() if k not in ("sha256",)}),
                    "status":"computed_descriptive_metric_threshold_unapproved"})
    by_parent={}
    for r in rows:by_parent.setdefault(r["parent"],[]).append(r)
    parents=[]
    for i in framework:
        rr=by_parent.get(i["id"],[])
        parents.append({"id":i["id"],"dimension":i["dimension"],"name":i["question"],
                        "atomic_checks":len(rr),"yes":sum(x["status"]=="yes" for x in rr),
                        "no":sum(x["status"]=="no" for x in rr),"unknown":sum(x["status"]=="unknown" for x in rr)})
    # Eligibility is distinct from scores; unknown cannot qualify automatically.
    def gate(field,pattern):
        vals=[r for r in records if r["field"]==field]
        if not vals:return "unknown"
        return "pass" if all(re.search(pattern,r["text"],re.I) for r in vals) else "fail"
    gates={"human":gate("species",r"^(homo sapiens|human)$"),"blood":gate("sample source",r"\b(blood|plasma|serum)\b"),"lcms":gate("analysis_type",r"LC[- ]?MS")}
    return {"study_id":sid,"title":summary.get("study_title"),"repository_sample_count":summary.get("number_of_samples"),
            "gates":gates,"parents":parents,"checks":rows,"scores":score(rows),"initial_scores":initial,
            "fetch_log":logs,"factor_audit":factors,"matrix_audit":matrices,"follow_up":follow,"llm_log":mlog,
            "raw_files_downloaded":0,"seconds":round(time.monotonic()-start,3)}


def export(report,path):
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    if path.exists() or path.with_suffix(".xlsx").exists():raise FileExistsError("Choose new output filename")
    path.parent.mkdir(parents=True,exist_ok=True)
    w=Workbook(); summary=w.active;summary.title="Summary"
    summary.append(["Study ID","Title","Gate","Dimension","Yes","No","Unknown","Coverage %","Known score %","Lower %","Upper %","Seconds"])
    checks=w.create_sheet("Atomic checks")
    checks.append(["Study ID","Parent","Atomic ID","Type","Criterion","Status","Score","Reason","Evidence URL","Field","Quote","Candidate count"])
    parents=w.create_sheet("38 indicators")
    parents.append(["Study ID","ID","Dimension","Indicator","Atomic checks","Yes","No","Unknown"])
    candidates=w.create_sheet("Follow-up evidence")
    candidates.append(["Study ID","Atomic ID","Candidate value","Evidence URL","Field","Quote","Review status"])
    matrix=w.create_sheet("Processed matrix audit")
    matrix.append(["Study ID","Analysis ID","Status","Rows","Features","Missing %","Zero %","Pooled QC rows","QC RSD features","Median QC RSD %","Scope / reason","URL"])
    audit=w.create_sheet("Factor audit")
    audit.append(["Study ID","Endpoint status","Rows","Expected samples","Unique repository IDs","Unique local IDs","Raw mapping fields","Pooled QC labels","Mapping check","Endpoint"])
    for s in report["studies"]:
        for m in s.get("matrix_audit",[]):
            matrix.append([s["study_id"],m.get("analysis_id"),m.get("status"),m.get("rows"),m.get("features"),m.get("missing_percent"),m.get("zero_percent"),m.get("matched_pooled_qc_rows"),m.get("qc_rsd_feature_count"),m.get("qc_median_rsd_percent"),m.get("scope") or m.get("reason"),m.get("url")])
        f=s.get("factor_audit",{}); c=f.get("counts",{})
        audit.append([s["study_id"],f.get("status"),c.get("rows"),c.get("expected_repository_sample_count"),
                      c.get("unique_repository_ids"),c.get("unique_local_ids"),c.get("nonempty_raw_mapping_fields"),
                      c.get("explicit_pooled_qc_labels"),f.get("mapping_status"),f.get("url")])
        for r in s["checks"]:
            for e in r["model_candidates"]:
                candidates.append([s["study_id"],r["id"],e.get("value"),e.get("url"),e.get("field"),e.get("quote"),e.get("status")])
        for kind,x in s["scores"].items():
            summary.append([s["study_id"],s["title"],str(s["gates"]),kind,x["yes"],x["no"],x["unknown"],x["coverage_percent"],x["known_only_percent"],x["lower_bound_percent"],x["upper_bound_percent"],s["seconds"]])
        for r in s["checks"]:
            e=r["evidence"][0] if r["evidence"] else {}
            checks.append([s["study_id"],r["parent"],r["id"],r["kind"],r["criterion"],r["status"],r["score"],r["reason"],e.get("url"),e.get("field"),e.get("quote"),len(r["model_candidates"])])
        for p in s["parents"]:
            parents.append([s["study_id"],p["id"],p["dimension"],p["name"],p["atomic_checks"],p["yes"],p["no"],p["unknown"]])
    for sheet,widths in [(summary,[15,58,38,18,10,10,12,14,16,14,14,12]),(checks,[15,12,14,18,52,12,10,52,52,23,72,15]),(parents,[15,12,28,36,15,10,10,12]),(candidates,[15,14,50,55,24,75,35]),(audit,[15,17,12,18,22,18,22,20,16,65]),(matrix,[15,15,22,12,12,15,15,18,18,18,75,65])]:
        for cell in sheet[1]:
            cell.fill=PatternFill("solid",fgColor="244A70");cell.font=Font(bold=True,color="FFFFFF")
        for i,width in enumerate(widths,1):sheet.column_dimensions[sheet.cell(1,i).column_letter].width=width
        sheet.freeze_panes="B2";sheet.auto_filter.ref=sheet.dimensions
        for row in sheet.iter_rows(min_row=2):
            for c in row:
                if isinstance(c.value,str):c.data_type="s"
                c.alignment=Alignment(vertical="top",wrap_text=True)
            sheet.row_dimensions[row[0].row].height=46
    w.save(path.with_suffix(".xlsx"))
    with path.open("x",encoding="utf8") as f:json.dump(report,f,ensure_ascii=False,indent=2)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--studies",nargs="+",default=DEMOS)
    p.add_argument("--framework",type=Path,default=Path("inputs/framework_sheet2_snapshot.xlsx"))
    p.add_argument("--model",default=MODEL)
    p.add_argument("--max-llm-calls",type=int,default=2,help="Per study; 0 disables model")
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if not 0<=a.max_llm_calls<=10 or a.out.suffix.lower()!=".json" or a.out.exists() or a.out.with_suffix(".xlsx").exists():
        p.error("Use 0-10 LLM calls per study and a new .json path")
    framework,_=read_framework(a.framework)
    if {r["id"] for r in framework}!={r[0].split(".")[0] for r in RULES}:
        p.error("Framework IDs and rule parents differ; review rubric before running")
    start=time.monotonic()
    studies=[]
    for sid in a.studies:
        print("Evaluating",sid,flush=True)
        r=run(sid,framework,a.model,a.max_llm_calls)
        studies.append(r)
        print(sid,r["scores"],"follow-up",r["follow_up"]["status"],flush=True)
    report={"version":VERSION,"rubric":"provisional binary screening; not validated scientific quality",
            "created_at":datetime.now(timezone.utc).isoformat(),"model":a.model,
            "elapsed_seconds":round(time.monotonic()-start,3),"atomic_rule_count":len(RULES),"studies":studies,
            "limitations":["Online evidence documentation score is not a scientific quality score.",
                "Quality checks requiring raw data or approved thresholds remain unknown.",
                "Unknown is not zero; score bounds reflect unknown conditions.",
                "A title-matched article and LLM quotes are candidates requiring semantic/identity review.",
                "No original spectra downloaded. Bounded processed tables and factors are read in memory, aggregate results only. No automated ranking on unvalidated weights.",
                "Regex matches with context guards remain provisional; publication candidates are not automatic scores. Manual reference benchmark is still required."]}
    export(report,a.out)
    print("Saved",a.out,a.out.with_suffix(".xlsx"),"seconds",report["elapsed_seconds"],flush=True)


if __name__=="__main__":main()
