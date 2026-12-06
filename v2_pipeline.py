"""V2: discover, normalize, verify, and screen resources using the original framework."""
import argparse,csv,json,re,time,urllib.parse,urllib.request
from collections import Counter
from pathlib import PurePosixPath
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
from v2_discovery import SOURCES,discover,fetch_json,clean,canonical,MW,EBI,GN,query_terms,relevant
from pipeline_v1 import collect,evaluate,audit_factors
from accuracy_v11 import audit_matrices
from screening import profile
from research import read_framework
from v1_rules import RULES
from v2_dimensions import apply_checks, dimension_summary
from v22_evidence import linked_sources, refine

VERSION="v2.2-evidence-screening"
ROOT=Path(__file__).resolve().parent
# Operational availability questions, not replacements for original indicator names.
CRITERIA={
"A1":("研究目的明确报告",["A1.1"]),
"A2":("来源人群与纳入排除条件均有描述",["A2.1","A2.2"]),
"A3":("有研究参与者人数（非数据库样本数）",[]),
"A4":("随访及失访信息均已报告",["A4.1","A4.2"]),
"A5":("时间顺序或重复测量明确报告",["A5.1"]),
"B1":("具体样本基质明确报告",[]),
"B2":("采样时间或条件明确报告",["B2.1"]),
"B3":("保存温度和样本前处理均报告",["B3.1","B3.2"]),
"B4":("异常样本或追踪处理规则明确报告",["B4.1"]),
"C1":("质谱仪器型号已报告",[]),
"C2":("色谱柱与梯度/流速信息均报告",["C2.1","C2.2"]),
"C3":("离子模式及质量范围或分辨率均报告",["C3.1","C3.2"]),
"C4":("有明确MS1/全扫描采集描述",["C4.1"]),
"C5":("有明确MS/MS采集描述；不是实际谱图验证",["C5.1"]),
"C6":("批次、运行顺序或随机化明确报告",["C6.1"]),
"D1":("混合QC和QC插入频率均报告",["D1.1","D1.2"]),
"D2":("空白样本/空白运行明确报告",["D2.1"]),
"D3":("实际QC精密度统计值已报告或计算",["D3.1"]),
"D4":("漂移或校准监测信息已报告",["D4.1"]),
"D5":("缺失处理/检测过滤明确报告，或已计算缺失率",["D5.1"]),
"D6":("校正/归一化与排除条件均报告",["D6.1","D6.2"]),
"E1":("特征或化学身份标识明确报告",["E1.1"]),
"E2":("鉴定等级或置信度方案已报告",["E2.1"]),
"E3":("谱库或标准品验证描述已报告",["E3.1"]),
"E4":("测量类型/信号单位明确报告",[]),
"E5":("检测限或定量限已报告",["E5.1"]),
"F1":("有数据入口及明确使用条件标签；不等于下载许可",["F1.2"]),
"F2":("样本、变量及单位有可核查的映射或解释；暂需完整核验",[]),
"F3":("分析软件或处理流程有明确描述；不代表已复现",["F3.1"]),
"G1":("跨队列人群可比性标准待确认",[]),
"G2":("跨队列样本与时间标准待确认",[]),
"G3":("跨队列化学身份标准待确认",[]),
"G4":("跨队列测量尺度标准待确认",[]),
"G5":("跨平台桥接或验证信息已报告",["G5.1"]),
"G6":("人群地理位置明确报告；不评价外推",["G6.1"]),
"H1":("健康结局测量/定义方法明确报告",["H1.1"]),
"H2":("统计模型与多重检验方法均报告",["H2.1","H2.2"]),
"H3":("敏感性分析或独立验证描述已报告",["H3.1"])}
def assess(framework,records,p):
    rows={x["id"]:x for x in evaluate(records)}
    resources=p["resources"];result=[]
    def resource(k):
        return resources[k]
    for f in framework:
        i=f["id"];criterion,ids=CRITERIA[i]; ev=[];status="Unknown";reason="缺少足以确认该操作条件的证据。"
        matches=[rows[x] for x in ids]
        for r in matches:ev+=r["evidence"][:3]
        if matches and all(x["status"]=="yes" for x in matches):
            status="1";reason="相关明确报告满足本阶段操作条件；未评价质量。"
        if i in ("A3","B1","C1","E4"):
            key={"A3":"participants","B1":"matrix","C1":"instrument","E4":"relative"}[i]
            x=resource(key);ev=x.get("evidence",[])
            if i=="E4" and p["units"]:
                status="1";reason="已报告测量单位；绝对定量须独立验证。"
                ev=[{"url":r["url"],"quote":r["text"],"field":r["field"],"scope":r.get("scope")} for r in records if r["field"]=="units"]
            elif x["status"] in ("reported","verified") and x.get("value") and (i!="B1" or re.search(r"\b(?:plasma|serum|whole blood|urine|saliva|feces|stool|tissue|myocardium|liver|brain|hair)\b",x["value"],re.I)):
                status="1";reason="已取得对应信息；未评价质量。"
        if i in ("D3","D5"):
            k="qc_median_rsd_percent" if i=="D3" else "missing_percent"
            for m in p["matrix_audit"]:
                if m.get("status")=="computed" and m.get(k) is not None:
                    status="1";reason="已计算描述性统计；不代表达标。"
                    ev.append({"url":m["url"],"field":k,"quote":str(m[k])+"%","scope":m["scope"]})
        if i=="F1":
            status="1" if p["license"] and p["study_url"] else "Unknown"
            reason="研究入口与许可证标签已报告；实际访问/使用权限未验证。" if status=="1" else reason
        if i=="F2":
            # A complete factor table alone is not a verified variable dictionary.
            ev=[x for k in ("factor","mapping","processed") for x in resource(k).get("evidence",[])]
            reason="样本/变量/单位字典及链接尚未完整验证。"
        if i in ("G1","G2","G3","G4"):
            status="Unknown";reason="跨队列整合标准待用户确认，不做推断。"
        # Only explicit, local acquisition statements establish absence. Contradictory evidence abstains.
        if i in ("C4","C5"):
            pattern=r"\b(?:MS/MS|MS2|tandem mass spectra)\s+(?:spectra\s+)?(?:were |was )?not (?:acquired|collected)\b|\bno MS/MS (?:spectra|data) (?:were |was )?(?:acquired|collected)\b" if i=="C5" else r"\b(?:MS1|full scan)\s+(?:data\s+)?(?:were |was )?not (?:acquired|collected)\b"
            neg=[{"url":r["url"],"quote":m.group(0),"field":r["field"],"scope":r.get("scope")} for r in records if r["field"]=="ms comments" for m in re.finditer(pattern,r["text"],re.I)]
            if neg:
                status="Unknown" if status=="1" else "0";ev+=neg;reason="存在冲突或不同采集范围，待复核。" if status=="Unknown" else "明确报告未采集相应数据。"
            if p["analysis_type"] and all(re.fullmatch(r"NMR(?: spectroscopy)?",v,re.I) for v in p["analysis_type"]):
                status="N/A";reason="明确为NMR检测，不适用MS采集指标。"
                ev=[{"url":r["url"],"quote":r["text"],"field":r["field"],"scope":r.get("scope")} for r in records if r["field"]=="analysis_type"]
        result.append({"id":i,"dimension":f["dimension"],"name":f["question"],"criterion":criterion,"status":status,"score":int(status) if status in ("0","1") else None,"reason":reason,"evidence":ev[:12]})
    return refine(apply_checks(result,records,p),records,p)

def record(field,text,url,scope=None):
    t=clean(text,5000)
    return {"field":field,"text":t,"url":url,"scope":scope} if t and t.lower() not in ("none","unknown","n/a","-") else None
def add(rr,field,text,url,scope=None):
    r=record(field,text,url,scope)
    if r:rr.append(r)
def text_fetch(u,limit=2_000_000):
    req=urllib.request.Request(u,headers={"User-Agent":"AutoResearch/2.0 public-metadata"})
    with urllib.request.urlopen(req,timeout=15) as f:b=f.read(limit+1)
    if len(b)>limit:raise ValueError("metadata file budget exceeded")
    return b.decode("utf-8-sig")
def annotation(v):return clean(v.get("annotationValue")) if isinstance(v,dict) else clean(v)
def mtbls(c):
    sid=c["id"]; u=EBI+"/metabolights/ws/studies/"+sid
    d=fetch_json(u);invest=d.get("isaInvestigation",{}); rr=invest.get("studies",[])
    st=next((x for x in rr if x.get("identifier")==sid),None)
    if not st or d.get("mtblsStudy",{}).get("studyStatus","").lower()!="public":raise ValueError("public study identity not verified")
    records=[];summary={"study_title":clean(st.get("title")) or c["title"],"number_of_samples":None}
    add(records,"study summary",st.get("description"),u)
    add(records,"license",d["mtblsStudy"].get("datasetLicense"),u)
    for a in st.get("assays",[]):
        tech=a.get("technologyPlatform","");scope=clean(a.get("filename")) or "ISA assay"
        if re.search(r"liquid chromatography.*(?:mass spectrometry|\bMS\b)|\bLC[- ]?MS\b",tech,re.I):add(records,"analysis_type","LC-MS",u,scope)
        elif re.search(r"\bNMR\b|nuclear magnetic resonance",tech,re.I):add(records,"analysis_type","NMR",u,scope)
        if "positive" in tech.lower():add(records,"ion_mode","positive",u,scope)
        if "negative" in tech.lower():add(records,"ion_mode","negative",u,scope)
    for protocol in st.get("protocols",[]):
        name=clean(protocol.get("name")).lower();desc=protocol.get("description")
        field="collection summary" if "collection" in name else "sampleprep summary" if "extract" in name else "chromatography summary" if "chromatography" in name else "ms comments"
        add(records,field,desc,u,"ISA protocol: "+name)
    logs=[{"url":u,"status":"ok","scope":"allowlisted ISA metadata only"}]
    # Retrieve only the sample metadata table named by the verified ISA study, not raw files.
    filename=st.get("filename","")
    if re.fullmatch(r"s_[A-Za-z0-9_.-]+\.txt",filename):
        src="https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/"+sid+"/"+urllib.parse.quote(filename,safe="")
        try:
            import io
            rows=list(csv.reader(io.StringIO(text_fetch(src)),delimiter="\t"))
            header=rows[0]; data=[x for x in rows[1:] if len(x)==len(header)]
            for j,key in enumerate(header):
                low=key.lower().strip()
                if low in ("characteristics[organism]","characteristics[species]","characteristics[organism part]","characteristics[sample type]","characteristics[material type]","characteristics[tissue]"):
                    vals=sorted({x[j].strip() for x in data if x[j].strip().lower() not in ("","na","n/a","not applicable","unknown")})
                    field="species" if low in ("characteristics[organism]","characteristics[species]") else "sample type"
                    for v in vals[:30]:
                        if field=="sample type" and re.search(r"^(?:experimental sample|pooled quality control sample|quality control|QC|blank sample)$",v,re.I):continue
                        add(records,field,v,src,"aggregate sample table distinct value")
                        if field=="sample type":add(records,"sample source",v,src,"aggregate sample table distinct value")
            if "Sample Name" in header:
                j=header.index("Sample Name");summary["number_of_samples"]=str(len({x[j] for x in data if x[j]}))
            logs.append({"url":src,"status":"ok","rows":len(data),"scope":"sample metadata only, no individual rows exported"})
        except (OSError,ValueError,IndexError) as ex:logs.append({"url":src,"status":"error","error":type(ex).__name__})
    return records,logs,summary

def file_inventory(names):
    # Only aggregate file-type counts. Never return filenames or download content.
    counts=Counter()
    for name in names:
        if not isinstance(name,str):continue
        low=name.lower()
        ext=next((x for x in (".mzml.gz",".mzxml.gz",".mzml",".mzxml",".raw",".wiff",".wiff2",".d",".mgf",".msp",".csv",".tsv",".xlsx",".txt",".zip",".tar.gz") if low.endswith(x)),None)
        counts[ext or "other"]+=1
    return dict(counts)

def inventory_records(rr,counts,u,scope):
    raw=[k for k in counts if k in (".raw",".wiff",".wiff2",".d",".mzml",".mzxml",".mzml.gz",".mzxml.gz")]
    if raw:
        add(rr,"raw data available","Yes",u,scope+"; file names only, not access or content")
        add(rr,"raw data file type(s)"," / ".join(raw),u,scope)

def remote_detail(c):
    repo=c["repository"];sid=c["id"];rr=[];logs=[];inventory={};title=c["title"];level="catalog"
    if repo=="doi" and re.fullmatch(r"10\.5281/zenodo\.\d+",sid,re.I):
        u="https://zenodo.org/api/records/"+sid.rsplit(".",1)[-1]
        d=fetch_json(u)
        if sid not in (d.get("doi"),d.get("conceptdoi")):raise ValueError("Zenodo DOI mismatch")
        title=clean(d.get("metadata",{}).get("title")) or title
        add(rr,"study summary",d.get("metadata",{}).get("description"),u,"Zenodo deposited record")
        license_=d.get("metadata",{}).get("license")
        if isinstance(license_,dict):add(rr,"license",license_.get("id"),u)
        files=d.get("files",[])
        inventory=file_inventory([f.get("key") for f in files if isinstance(f,dict)])
        inventory_records(rr,inventory,u,"Zenodo public file listing")
        logs.append({"url":u,"status":"ok","scope":"Zenodo primary metadata; listed files only","file_count":len(files),"formats":inventory})
        level="primary_metadata"
    elif repo=="ega":
        u="https://metadata.ega-archive.org/"+("datasets/" if sid.startswith("EGAD") else "studies/")+sid
        d=fetch_json(u)
        if d.get("accession_id")!=sid:raise ValueError("EGA accession mismatch")
        title=clean(d.get("title")) or title
        add(rr,"study summary",d.get("description"),u,"EGA public metadata; controlled access")
        logs.append({"url":u,"status":"ok","scope":"EGA public metadata, not permission or file access","access_type":clean(d.get("access_type"))})
        level="primary_metadata"
    elif repo=="massive":
        rr,logs,_=generic(c)
        u=GN+"/api/datasets/"+sid+"/files"
        try:
            d=fetch_json(u)
            # The requested accession is in the native endpoint. No cross-study links assumed.
            files=d.get("files") if isinstance(d,dict) else d
            if not isinstance(files,list):raise ValueError("unrecognized file listing")
            names=[next((x.get(k) for k in ("name","filename","path","filepath") if isinstance(x.get(k),str)),None) if isinstance(x,dict) else x for x in files]
            if files and not any(names):raise ValueError("unrecognized filename schema")
            inventory=file_inventory(names);inventory_records(rr,inventory,u,"GNPS public file listing")
            logs.append({"url":u,"status":"ok","scope":"file listing only","file_count":len(files),"formats":inventory})
        except (OSError,ValueError,KeyError,TypeError) as ex:logs.append({"url":u,"status":"error","error":type(ex).__name__,"reason":str(ex)[:120]})
    return rr,logs,{"study_title":title,"number_of_samples":None},level,inventory
def generic(c):
    rr=[];u=c["source_urls"][0] if c["source_urls"] else c["url"]
    # Indexed text is not primary methods evidence. Use structured species/platform only
    # from the native GNPS catalog. Never promote search snippets to actual data.
    if c["repository"]=="massive" and "massive" in c["sources"]:
        species=c["species"]
        if re.fullmatch(r"Homo sapiens(?: \(NCBITaxon:9606\))?",species,re.I):add(rr,"species","Homo sapiens",u,"GNPS native catalog")
        elif species and ";" not in species:add(rr,"species",species,u,"GNPS native catalog")
        add(rr,"ms_instrument_name",c["metadata"].get("instrument"),u,"GNPS native catalog")
        if re.search(r"\bLC[- ]?(?:HR)?MS\b",c["metadata"].get("keywords",""),re.I):add(rr,"analysis_type","LC-MS",u,"GNPS catalog keyword; reported only")
    return rr,[{"url":u,"status":"ok","scope":"catalog candidate; no primary study content verification"}],{"study_title":c["title"],"number_of_samples":c["sample_count"]}

def gate_values(rr,field,positive,negative=None):
    vals=[r["text"] for r in rr if r["field"]==field]
    if not vals:return "unknown"
    a=[bool(re.search(positive,v,re.I)) for v in vals]
    b=[bool(re.search(negative,v,re.I)) for v in vals] if negative else [False]*len(vals)
    if all(a) and not any(b):return "pass"
    if all(b) and not any(a):return "fail"
    return "unknown"
def inspect(c,framework,required,do_matrices=True):
    start=time.monotonic();repo=c["repository"];sid=c["id"];factors={};matrices=[];level="catalog";logs=[];rr=[];inventory={};summary={"study_title":c["title"],"number_of_samples":c["sample_count"]}
    try:
        if repo=="workbench":
            rr,logs,summary=collect(sid)
            if summary:level="primary_metadata"
            factors=audit_factors(sid,summary.get("number_of_samples"))
            if do_matrices:matrices=audit_matrices(sid,rr)
        elif repo=="metabolights":
            rr,logs,summary=mtbls(c);level="primary_metadata"
        elif repo in ("doi","ega","massive"):
            rr,logs,summary,level,inventory=remote_detail(c)
            if not logs:rr,logs,summary=generic(c)
        else:rr,logs,summary=generic(c)
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as ex:
        logs.append({"url":c["url"],"status":"error","error":type(ex).__name__,"reason":str(ex)[:160]})
    try:
        extra,links,articles,enrich_logs=linked_sources(sid,rr) if level=="primary_metadata" else ([],[],[],[])
    except (OSError,ValueError,TypeError,AttributeError,KeyError) as ex:
        extra,links,articles,enrich_logs=[],[],[],[{"url":c["url"],"status":"error","scope":"supplementary evidence; native record retained","error":type(ex).__name__}]
    rr+=extra;logs+=enrich_logs
    # Never use Workbench-specific fabricated URLs in cross-repository reports.
    p=profile(sid,rr,logs,summary,factors,matrices)
    p.update(study_url=c["url"],title=summary.get("study_title") or c["title"],repository=repo,discovery=c,verification_level=level,file_inventory=inventory,linked_datasets=links,linked_articles=articles,access_type="controlled_catalog" if repo in ("ega","dbgap") else "unverified")
    if repo!="workbench":
        p.update(summary_url=c["url"],analysis_url=c["url"],factors_url=c["url"],population_url=c["url"])
        p["ready"]=["已找到数据集记录"] if c["title"]!=sid else []
        if level=="primary_metadata":p["ready"]+=["研究画像"]
        if inventory:p["ready"]+=["文件清单/格式统计"]
        if any(x.get("scope")=="sample metadata only, no individual rows exported" for x in logs):p["ready"]+=["样本元数据"]
        p["capabilities"]=[{"name":x,"state":"ready","reason":"公开元数据已读取"} for x in p["ready"]]+[{"name":"测量表统计 / 原始谱图处理","state":"unknown","reason":"当前跨库深度适配尚未验证数值表或谱图"}]
        if repo in ("ega","dbgap"):p["capabilities"].append({"name":"受控访问数据","state":"unknown","reason":"需独立申请访问并验证授权；未下载或申请"})
    # Separate three eligibility requirements; optional MS2 and absolute concentration.
    gates={"human":gate_values(rr,"species",r"^(homo sapiens|human)$",r"^(?:mus musculus|rattus norvegicus|arabidopsis thaliana|bos taurus|sus scrofa|mus <mouse, genus>.*)$"),
           "blood":gate_values(rr,"sample source",r"\b(?:blood|plasma|serum)\b",r"^(?:urine|saliva|feces|stool|hair|brain|liver|kidney|cell culture)$"),
           "lcms":gate_values(rr,"analysis_type",r"^LC[- ]?MS$",r"^(?:NMR|GC[- ]?MS|MS\(Dir\. Inf\.\)|direct infusion(?: MS)?)$")}
    p["original_indicators"]=assess(framework,rr,p)
    by={x["id"]:x for x in p["original_indicators"]}
    gates["ms2"]={"1":"pass","0":"fail","N/A":"fail"}.get(by["C5"]["status"],"unknown")
    gates["absolute"]="fail" if p["resources"]["absolute"]["status"]=="absent" else "unknown"
    p["gates"]=gates
    p["eligibility"]="out_of_scope" if any(gates[k]=="fail" for k in required) else "in_scope" if all(gates[k]=="pass" for k in required) else "review"
    counts=Counter(x["status"] for x in p["original_indicators"])
    known=counts["1"]+counts["0"]; applicable=len(framework)-counts["N/A"]
    p["availability"]={"counts":dict(counts),"coverage":round(100*known/applicable,1) if applicable else None,"known_only":round(100*counts["1"]/known,1) if known else None}
    p["dimensions"]=dimension_summary(p["original_indicators"])
    p["seconds"]=round(time.monotonic()-start,2)
    return p

def run(query,sources,limit,required,explicit,framework,do_matrices=True,progress=lambda *a:None):
    start=time.monotonic()
    progress("stage",{"stage":"discover"})
    candidates,logs=discover(query,sources,limit,explicit,progress=progress)
    progress("stage",{"stage":"verify","total":len(candidates)})
    def one(c):
        try:p=inspect(c,framework,required,do_matrices)
        except Exception as ex:
            # Preserve failed candidate and an auditable error rather than silently dropping it.
            p=profile(c["id"],[],[],{}, {},[])
            p.update(title=c["title"],study_url=c["url"],summary_url=c["url"],analysis_url=c["url"],factors_url=c["url"],repository=c["repository"],discovery=c,verification_level="error",eligibility="review",gates={k:"unknown" for k in ("human","blood","lcms","ms2","absolute")},original_indicators=assess(framework,[],p),availability={"counts":{"Unknown":len(framework)},"coverage":0,"known_only":None},fetch_log=[{"url":c["url"],"status":"error","error":type(ex).__name__}],ready=[],capabilities=[],seconds=0)
        p["dimensions"]=dimension_summary(p["original_indicators"])
        terms=query_terms(query);hits=relevant({**c,"title":p["title"],"description":c["description"]+" "+p.get("population_excerpt","")+" "+" ".join(p.get("units",[]))+" "+str(p["resources"]["matrix"].get("value") or "")},terms)
        p["discovery"]["matched_terms"]=hits
        p["query_match"]="full" if terms and len(hits)==len(terms) else "partial" if hits else "index_only" if c["metadata"].get("retrieval_query_verified") else "not_confirmed"
        progress("study",{"id":p["study_id"],"repository":p["repository"],"eligibility":p["eligibility"],"level":p["verification_level"]})
        return p
    with ThreadPoolExecutor(max_workers=3) as pool:studies=list(pool.map(one,candidates))
    return {"version":VERSION,"query":query,"required":required,"limit_per_source":limit,"sources":logs,"framework":framework,"studies":studies,"elapsed_seconds":round(time.monotonic()-start,2),"created_at":datetime.now(timezone.utc).isoformat(),"limitations":["Bounded discovery, not exhaustive internet coverage","Exact accession/DOI deduplication only; no cohort identity merge","Availability conditions are provisional and do not score scientific quality; A-H summarized independently, G deferred; no aggregate quality score","Catalog-only entries remain leads until verified; no original spectra downloaded","Deep numeric checks currently Workbench only; other sources require additional adapters","Optional absolute quantitation gate is conservative: relative scale can fail, positive calibration evidence not yet automated","Text matching is lexical, not exhaustive semantic retrieval","Explicit cross-deposit and repository DOI links are enriched where available; article candidates are not automatic scores"]}
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query",default="plasma metabolomics")
    parser.add_argument("--sources",nargs="+",choices=list(SOURCES),default=list(SOURCES))
    parser.add_argument("--limit",type=int,default=3)
    parser.add_argument("--require",nargs="+",choices=["human","blood","lcms","ms2","absolute"],default=["human","blood","lcms"])
    parser.add_argument("--ids",nargs="*",default=[])
    parser.add_argument("--framework",type=Path,default=ROOT/"inputs/framework_sheet2_snapshot.xlsx")
    parser.add_argument("--metadata-only",action="store_true")
    parser.add_argument("--out",type=Path,required=True)
    a=parser.parse_args()
    if not 1<=a.limit<=10 or not query_terms(a.query) or len(a.ids)>10 or any(not canonical(i)[0] for i in a.ids):parser.error("Valid search terms, 1-10 per source and up to ten valid IDs required")
    fw,_=read_framework(a.framework)
    if len(fw)!=38 or set(CRITERIA)!={x["id"] for x in fw}:parser.error("Original 38-indicator framework required")
    from v2_report import export
    r=run(a.query,a.sources,a.limit,a.require,a.ids,fw,not a.metadata_only,lambda kind,d:print(json.dumps({"event":kind,**d},ensure_ascii=False),flush=True))
    print(export(r,a.out),flush=True)
if __name__=="__main__":main()
