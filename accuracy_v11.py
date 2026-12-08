"""Conservative evidence guards, accession-linked literature and bounded matrix audit."""
import csv
import hashlib
import io
import json
import math
import re
import statistics
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

BASE="https://www.metabolomicsworkbench.org"
EPMC="https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
NCBI="https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
MISSING={"","na","n/a","nan","null","nd","not detected"}
# Only checks with narrow, structured evidence may bypass the prose context guard.
STRUCTURED={"sample type","sample source","ms_instrument_name","column_name","ion_mode","units","license","raw data available","total subjects","collision energy","aggregate factor qc labels"}
NEG=re.compile(r"\b(?:no|not|never|without|neither|unable to|failed to|lack(?:s|ing|ed)?|wasn't|weren't|didn't|couldn't)\b",re.I)
HEDGE=re.compile(r"\b(?:may|might|could|should|would|planned to|intended to|will be|recommended|future studies|previous studies|for example)\b",re.I)


def guard_positive(field, text, match, ident):
    """Abstain on ambiguous prose. Does not claim semantic entailment."""
    if field in STRUCTURED:
        return None
    # Sentence fragment around exact match, bounded by punctuation except decimal points.
    left=max(text.rfind(". ",0,match.start()),text.rfind("; ",0,match.start()),text.rfind("\n",0,match.start()))+1
    ends=[i for i in (text.find(". ",match.end()),text.find("; ",match.end()),text.find("\n",match.end())) if i>=0]
    right=min(ends) if ends else len(text)
    context=text[max(left,match.start()-150):min(right,match.end()+120)]
    # "not detected in" is a positive report of detection filtering, not absence of reporting.
    if ident=="D5.1":
        context=re.sub(r"\bnot detected in\b","detection filter",context,flags=re.I)
    if NEG.search(context):return "negated_or_ambiguous_context"
    if HEDGE.search(context):return "hypothetical_or_other_study_context"
    return None


def bounded_fetch(url,limit=8_000_000,timeout=12):
    req=urllib.request.Request(url,headers={"User-Agent":"CohortAutoResearch/1.1"})
    with urllib.request.urlopen(req,timeout=timeout) as response:
        body=response.read(limit+1)
    if len(body)>limit:raise ValueError("response_budget_exceeded")
    return body.decode("utf-8",errors="strict")


def linked_literature(sid, title, records, fetcher=bounded_fetch):
    """Accession search and independent XML check. Related publications are candidates only."""
    logs=[]
    def attempt(url):
        try:
            text=fetcher(url)
            logs.append({"url":url,"status":"ok"})
            return text
        except (OSError,ValueError) as exc:
            logs.append({"url":url,"status":"error","error":type(exc).__name__,"detail":str(exc)[:160]})
            return None
    q=EPMC+urllib.parse.urlencode({"query":sid,"format":"json","resultType":"core","pageSize":5})
    raw=attempt(q); pmcs=[]
    if raw:
        try:
            hits=json.loads(raw).get("resultList",{}).get("result",[])
            pmcs=[h.get("pmcid") for h in hits if re.fullmatch(r"PMC\d+",str(h.get("pmcid","")))]
        except (ValueError,TypeError,AttributeError):pass
    if not pmcs:
        url=NCBI+"esearch.fcgi?"+urllib.parse.urlencode({"db":"pmc","term":sid+"[All Fields]","retmode":"json","retmax":4})
        raw=attempt(url)
        if raw:
            try:pmcs=["PMC"+x for x in json.loads(raw).get("esearchresult",{}).get("idlist",[]) if str(x).isdigit()]
            except (ValueError,TypeError,AttributeError):pass
    out=[]
    for pmc in list(dict.fromkeys(pmcs))[:2]:
        url=NCBI+"efetch.fcgi?"+urllib.parse.urlencode({"db":"pmc","id":pmc[3:],"retmode":"xml"})
        raw=attempt(url)
        if not raw:continue
        try:
            root=ET.fromstring(raw)
            # Require the accession in article prose, not only references.
            article=root.find(".//article")
            if article is None and root.tag=="article":article=root
            if article is None:continue
            body=article.find("./body")
            back=article.find("./back")
            if body is None:continue
            def flat(el):return " ".join("".join(el.itertext()).split())
            accessible=[body]+([back] if back is not None else [])
            access=[flat(p) for node in accessible for p in node.iter("p") if re.search(r"\b"+sid+r"\b",flat(p),re.I) and re.search(r"deposit|available|accession|workbench|repository",flat(p),re.I)]
            if not access:continue
            source="https://pmc.ncbi.nlm.nih.gov/articles/"+pmc+"/"
            for sec in body.iter("sec"):
                heading=sec.find("./title")
                name=flat(heading) if heading is not None else ""
                if not re.search(r"method|material|sample|quality|metabolom|mass spectrom|data analy|statistic|result|HRMS|non.targeted|cohort|acquisition|chemical identif|confidence level|chemical confirmation|data processing|tissue processing|sample handling|chemical analys|feature|clustering",name,re.I):continue
                for p in sec.findall("./p"):
                    t=flat(p)
                    if t:out.append({"field":"article methods","text":t[:3500],"url":source,"scope":name+"; article explicitly links "+sid+"; verify analysis scope"})
                    if len(out)>=80:break
                if len(out)>=80:break
            if out:
                return out,{"status":"accession_linked_fulltext","url":source,"pmcid":pmc,"accession_evidence":access[0][:400],"attempts":logs}
        except (ET.ParseError,ValueError,AttributeError):continue
    return [],{"status":"no_verified_accession_fulltext","attempts":logs}


def matrix_statistics(text,expected_samples,qc_ids=()):
    """Validate sample-row TSV and compute descriptive missingness/RSD, not pass/fail."""
    rows=csv.reader(io.StringIO(text),delimiter="\t")
    header=next(rows,[])
    if len(header)<3 or header[0].strip().casefold()!="samples" or header[1].strip().casefold()!="class":
        return {"status":"no_numeric_matrix","reason":"Expected Samples, Class, feature columns"}
    nfeatures=len(header)-2
    if len(set(header[2:]))!=nfeatures or any(not x.strip() for x in header[2:]):
        return {"status":"invalid_matrix","reason":"Duplicate or empty feature names"}
    seen=set(); missing=0; numeric=0; zero=0; invalid=0
    qcset=set(qc_ids); qc_n=0
    # Store only QC numeric columns; bounded response caps memory.
    qvals=[[] for _ in range(nfeatures)]
    for row in rows:
        if not row or not any(row):continue
        if len(row)!=len(header) or not row[0] or row[0] in seen:
            return {"status":"invalid_matrix","reason":"Nonrectangular table or duplicate sample ID"}
        sid=row[0];seen.add(sid)
        isqc=sid in qcset
        qc_n+=isqc
        for j,s in enumerate(row[2:]):
            s=s.strip()
            if s.casefold() in MISSING:missing+=1;continue
            try:
                v=float(s)
                if not math.isfinite(v):raise ValueError()
            except ValueError:
                invalid+=1;continue
            numeric+=1;zero+=v==0
            if isqc:qvals[j].append(v)
    if not seen or invalid or not numeric:
        return {"status":"invalid_matrix","reason":"No numeric data or unrecognized tokens","invalid_cells":invalid}
    # Exact set match is needed for an interpretation over the deposited study; subset is descriptive only.
    exp=set(expected_samples)
    if not exp or not seen.issubset(exp):
        return {"status":"unmatched_samples","rows":len(seen),"features":nfeatures,"reason":"Matrix sample IDs cannot be reconciled with factors"}
    rsds=[]
    for vals in qvals:
        # At least 3 finite observations, positive mean, nonnegative signal.
        if len(vals)>=3 and min(vals)>=0 and statistics.mean(vals)>0:
            rsds.append(100*statistics.stdev(vals)/statistics.mean(vals))
    return {"status":"computed","rows":len(seen),"features":nfeatures,"matrix_cells":len(seen)*nfeatures,
            "numeric_cells":numeric,"missing_cells":missing,"zero_cells":zero,
            "missing_percent":round(100*missing/(len(seen)*nfeatures),4),
            "zero_percent":round(100*zero/(len(seen)*nfeatures),4),
            "all_factor_samples_present":seen==exp,"matched_pooled_qc_rows":qc_n,
            "qc_rsd_feature_count":len(rsds),"qc_median_rsd_percent":round(statistics.median(rsds),4) if rsds else None,
            "scope":"Deposited processed table only; zero not treated as missing; RSD over explicitly pooled QC with >=3 finite nonnegative observations; no quality threshold applied."}


def audit_matrices(sid,records,fetcher=bounded_fetch,max_analyses=2):
    """Only aggregate numeric results; never save sample-level records or matrices."""
    aids=list(dict.fromkeys(r["scope"] for r in records if r.get("scope") and re.fullmatch(r"AN\d{6}",str(r["scope"]))))
    if not aids:return [{"status":"skipped","reason":"No verified analysis IDs"}]
    url=BASE+"/rest/study/study_id/"+sid+"/factors"
    try:
        data=json.loads(fetcher(url))
        rr=[data] if isinstance(data,dict) and data.get("study_id") else list(data.values())
        if not rr or any(not isinstance(r,dict) or r.get("study_id")!=sid for r in rr):
            raise ValueError("factor identity mismatch")
        ids=[r.get("local_sample_id") for r in rr]
        if any(not isinstance(x,str) or not x for x in ids) or len(ids)!=len(set(ids)):
            raise ValueError("missing or duplicate local sample identifiers")
        qc=[r["local_sample_id"] for r in rr if re.search(r"(?:^|[|])\s*(?:Subject_ID|Sample Type):\s*(?:PooledQAQC|Pooled QC|Study Pool|QC Study Pool)(?:\s*[|]|\s*$)",str(r.get("factors","")),re.I)]
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as ex:
        return [{"url":url,"status":"error","error":type(ex).__name__,"reason":str(ex)[:160]}]
    def one(aid):
        src=BASE+"/rest/study/analysis_id/"+aid+"/datatable"
        try:
            txt=fetcher(src)
            return dict(matrix_statistics(txt,ids,qc),analysis_id=aid,url=src,response_bytes=len(txt.encode("utf8")),sha256=hashlib.sha256(txt.encode("utf8")).hexdigest())
        except (OSError,ValueError,TypeError) as ex:return {"analysis_id":aid,"url":src,"status":"error","reason":str(ex)[:160],"error":type(ex).__name__}
    with ThreadPoolExecutor(max_workers=2) as pool:out=list(pool.map(one,aids[:max_analyses]))
    if len(aids)>max_analyses:out.append({"status":"budget_limited","remaining_analyses":len(aids)-max_analyses})
    return out
