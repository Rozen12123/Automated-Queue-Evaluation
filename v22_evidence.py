"""V2.2 conservative evidence predicates and bounded cross-source enrichment."""
import re,json,urllib.parse,xml.etree.ElementTree as ET
from v2_discovery import fetch_json,clean
from accuracy_v11 import bounded_fetch,guard_positive
from v2_dimensions import evidence,find

def linked_sources(sid,records,fetch=fetch_json,fetch_text=bounded_fetch):
    """Only explicit accession links or repository-declared publication DOIs.
    Article content is kept separately, not broadcast into assay-specific fields.
    """
    logs=[];links=[];extra=[];articles=[]
    def attempt(u,fn):
        try:
            x=fn(u);logs.append({"url":u,"status":"ok","scope":"bounded evidence enrichment"});return x
        except (OSError,ValueError,TypeError,KeyError,AttributeError) as ex:
            logs.append({"url":u,"status":"error","error":type(ex).__name__,"reason":str(ex)[:160]});return None
    if re.fullmatch(r"ST\d{6}",sid):
        q="https://www.omicsdi.org/ws/dataset/search?"+urllib.parse.urlencode({"query":sid,"size":6})
        d=attempt(q,fetch)
        for x in (d or {}).get("datasets",[])[:6]:
            mid=x.get("id","")
            if not re.fullmatch(r"MSV\d{9}",mid) or x.get("source")!="gnps" or not re.search(r"\bMetabolomics Workbench\s+"+sid+r"\b",x.get("title") or "",re.I):continue
            u="https://www.omicsdi.org/ws/dataset/gnps/"+mid
            detail=attempt(u,fetch)
            if not detail or detail.get("accession")!=mid or not re.search(r"\bMetabolomics Workbench\s+"+sid+r"\b",detail.get("name") or "",re.I):continue
            candidates=detail.get("additional",{}).get("full_dataset_link",[])
            native=next((z for z in candidates if re.fullmatch(r"https://massive\.ucsd\.edu/ProteoSAFe/dataset\.jsp\?task=[a-fA-F0-9]{32}",z)),None)
            if not native:continue
            raw=attempt(native,fetch_text)
            if not raw:continue
            t=clean(raw,200000)
            desc=clean(detail.get("description"),3000)
            # Exact title link and matching description in native HTML, not index alone.
            if not re.search(r"\b"+mid+r"\b",t,re.I) or not re.search(r"\b"+sid+r"\b",t,re.I) or not desc:continue
            # Compare normalized full sentences, since HTML layout may insert whitespace.
            sentences=[z.strip() for z in re.split(r"(?<=[.!?])\s+",desc) if len(z.strip())>35]
            confirmed=[z for z in sentences if z.lower() in t.lower()]
            if not confirmed:continue
            links.append({"id":mid,"url":native,"relation":"explicit_workbench_accession_in_native_record","evidence":detail["name"]})
            for z in confirmed:
                if re.search(r"\b(?:blood|plasma|serum|sample|EDTA)\b",z,re.I):
                    extra.append({"field":"collection summary","text":z,"url":native,"scope":"linked deposit "+mid+"; sample description"})
                    if re.search(r"\b(?:processed (?:to|into) plasma|plasma samples|plasma was)\b",z,re.I):
                        extra.append({"field":"sample type","text":"plasma","url":native,"scope":"linked deposit "+mid+"; normalized from: "+z})
            break
    dois=[]
    for r in records:
        if r["field"]=="publications":
            dois.extend(re.findall(r"10\.\d{4,9}/[^\s,;<>]+",r["text"]))
    for doi in list(dict.fromkeys(x.rstrip(".") for x in dois))[:1]:
        u="https://www.ebi.ac.uk/europepmc/webservices/rest/search?"+urllib.parse.urlencode({"query":'DOI:"'+doi+'"',"format":"json","resultType":"core","pageSize":3})
        d=attempt(u,fetch)
        hits=[x for x in (d or {}).get("resultList",{}).get("result",[]) if str(x.get("doi","")).lower()==doi.lower()]
        if len(hits)!=1:continue
        h=hits[0];pmc=h.get("pmcid","");landing="https://doi.org/"+doi
        a={"doi":doi,"url":landing,"title":h.get("title"),"scope":"repository-declared publication; paper-level evidence only","paragraphs":[]}
        if h.get("abstractText"):
            a["paragraphs"].append({"text":clean(h["abstractText"],3500),"section":"Abstract","url":landing})
        if re.fullmatch(r"PMC\d+",pmc):
            u="https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?"+urllib.parse.urlencode({"db":"pmc","id":pmc[3:],"retmode":"xml"})
            raw=attempt(u,fetch_text)
            if raw:
                try:
                    root=ET.fromstring(raw)
                    art=root if root.tag=="article" else root.find(".//article")
                    if art is not None and any((x.text or "").lower()==doi.lower() for x in art.findall(".//article-id[@pub-id-type='doi']")):
                        src="https://pmc.ncbi.nlm.nih.gov/articles/"+pmc+"/"
                        for sec in art.findall(".//body//sec"):
                            heading=" ".join("".join(sec.find("title").itertext()).split()) if sec.find("title") is not None else ""
                            if not re.search(r"method|result|validation|model|participant|clinical|quantification|metabol",heading,re.I):continue
                            for p in sec.findall("./p"):
                                t=" ".join("".join(p.itertext()).split())
                                if re.search(r"ultrasound|gestational age|validation|cross.validation|regression|multiple test|false discovery|FDR|clinical outcome|inclusion|exclusion",t,re.I):
                                    a["paragraphs"].append({"text":t[:3500],"section":heading,"url":src})
                                if len(a["paragraphs"])>=24:break
                            if len(a["paragraphs"])>=24:break
                        a["url"]=src
                except (ET.ParseError,AttributeError):pass
        articles.append(a)
    return extra,links,articles,logs

def refine(items,records,p):
    """Parent 1 only for named operational condition. Never a quality verdict."""
    def matches(fields,pat):
        return find(records,fields,pat)
    def setrow(x,criterion,ev,reason=None):
        old=x.get("evidence",[])
        x.update(criterion=criterion,status="1" if ev else "Unknown",score=1 if ev else None,
                 evidence=(ev or old)[:12],evidence_level="reported" if ev else "unresolved",
                 reason=reason if ev and reason else "已明确报告本操作条件；不是质量合格。" if ev else "证据不足以满足全部操作条件；原有相关证据保留。")
    def intersection(a,b):
        # Only same named assay/protocol or same text record, not independent assay IDs.
        return [x for x in a if any(x.get("scope")==y.get("scope") and x.get("url")==y.get("url") and (x.get("scope") is not None or x.get("quote")==y.get("quote")) for y in b)]
    def same_scope(a,b):
        return intersection(a,b)+intersection(b,a)
    for x in items:
        i=x["id"]
        if x["status"]=="N/A":continue
        if i=="A2":
            f=("collection summary","study summary")
            pop=matches(f,r"\b(?:participants|patients|women|men|subjects|controls)\s+(?:were\s+)?(?:recruited|enrolled|selected|included)\s+(?:from|at|in)\s+[^.;]{5,100}")
            criteria=matches(f,r"\b(?:inclusion criteria|exclusion criteria|eligible if|excluded if|included if)\s*(?:were|included|comprised|:)?\s+[^.;]{12,120}")
            setrow(x,"明确来源人群及具体纳入/排除条件（非关键词）",pop+criteria if pop and criteria else [])
        elif i=="A3" and x["status"]=="Unknown":
            ev=matches(("study summary","collection summary"),r"\b\d+\s+(?:uninfected |infected |healthy |postoperative )*(?:patients|participants|women|men|subjects|healthy controls)\b")
            # A single group count is evidence of a reported count, not total sample size.
            if ev:setrow(x,"明确本研究参与者人数或分组人数；不判断样本量充分性",ev,"报告人数线索（可能仅为分组人数）；总人数需独立核查。")
        elif i=="B2":
            ev=matches(("collection summary",),r"\b(?:blood|samples?|plasma|serum)\b[^.;]{0,110}\b(?:drawn|collected|sampling|EDTA|fasting|weekly|rest|exercise)\b|\bweekly blood draws\b")
            if ev:setrow(x,"明确采样条件或时间",ev)
        elif i=="B3":
            storage=matches(("storage conditions",),r"[-−]\s*\d+\s*°?\s*(?:C|℃)")
            storage+=matches(("sampleprep summary","collection summary"),r"\b(?:stored|storage|kept|preserved|frozen)\b[^.;]{0,60}?[-−]\s*\d+\s*(?:°?\s*C\b|℃|(?=\s+in the (?:biorepository|freezer)))")
            prep=matches(("sampleprep summary","collection summary"),r"\b(?:centrifug\w+|protein precipitation|extracted (?:with|using)|processed (?:to|into) plasma|mixed with precooled)\b")
            setrow(x,"明确样本保存条件与前处理步骤；孵育/离心温度不是保存温度",storage+prep if storage and prep else [])
        elif i=="C2":
            col=matches(("column_name",),r"\S.+")
            flow=matches(("flow gradient","chromatography summary"),r"\b(?:gradient|flow rate)\b[^.;]{0,80}\d|(?:\d+(?:\.\d+)?\s*mL/min)")
            both=same_scope(col,flow)
            # Free-text protocol can independently describe both conditions in one scope.
            for r in records:
                if r["field"]=="chromatography summary" and re.search(r"\b(?:column|C18|HILIC)\b",r["text"],re.I) and re.search(r"\bgradient\b[^.;]{0,100}\d|\d+(?:\.\d+)?\s*mL/min",r["text"],re.I):
                    both+= [evidence(r)]
            setrow(x,"同一分析/色谱方案明确色谱柱及梯度或流速；不跨分析拼接",both)
        elif i=="C6":
            ev=matches(("sampleprep summary","ms comments"),r"\b(?:injection sequence|run order|analysis sequence)\b[^.;]{0,100}\b(?:available|provided|recorded|listed|file|table|supplementary)\b")
            setrow(x,"完整分析序列或进样顺序记录明确提供；随机化/批次描述仅为线索",ev)
        elif i=="D4":
            ev=matches(("ms comments","chromatography summary"),r"\b(?:signal|retention.time|mass accuracy)\s+drift\b[^.;]{0,100}\b(?:monitored|measured|evaluated|assessed|was|were)\b|\b(?:monitored|measured|evaluated)\b[^.;]{0,80}\b(?:signal|retention.time|mass accuracy)\s+drift\b")
            setrow(x,"明确监测仪器运行稳定性/漂移；单次校准不够",ev)
        elif i=="E4" and x["status"]=="Unknown":
            ev=matches(("units",),r"^(?:micro|nano|milli|pico)?molar$|^micromol(?:es)?/l$")
            if ev:setrow(x,"明确可解释测量尺度或浓度单位；不证明绝对校准",ev)
        elif i=="F3":
            software=matches(("ms comments","data analysis"),r"\b(?:apLCMS|xMSanalyzer|Progenesis|MassHunter|MZmine|XCMS|Compound Discoverer|MS-DIAL|ACD/1D NMR Manager)\b")
            proc=matches(("ms comments","data analysis"),r"\b(?:peak (?:alignment|picking|integration|detection|area extraction)|retention.time correction|normaliz\w+|feature extraction|bucketing)\b")
            setrow(x,"具名处理工具及实际处理步骤均报告；仅文件转换不够",same_scope(software,proc) or [evidence(r) for r in records if r["field"] in ("ms comments","data analysis") and any(z["url"]==r["url"] and z["scope"]==r.get("scope") and z["quote"] in r["text"] for z in software) and any(z["url"]==r["url"] and z["scope"]==r.get("scope") and z["quote"] in r["text"] for z in proc)])
        elif i=="C5" and x["status"]=="1":
            quotes=" ".join(e["quote"] for e in x["evidence"])
            x["sample_scope"]="QC-only described" if re.search(r"\b(?:QC|quality control)(?:\s+samples?|\s+only)\b",quotes,re.I) else "acquisition described; sample coverage unknown"
            x["reason"]+=" "+("证据涉及QC样本；未证明研究样本具有MS2。" if x["sample_scope"].startswith("QC") else "研究样本覆盖范围未核实。")
        # Linked-paper evidence remains explicitly provisional, not automatic score.
        if i in ("H1","H2","H3") and x["status"]=="Unknown":
            pat={"H1":r"ultrasound|clinical outcome|diagnos|gestational age","H2":r"regression|linear model|false discovery|FDR|multiple test","H3":r"cross.validation|validation cohort|independent validation|validated"}[i]
            candidates=[]
            for a in p.get("linked_articles",[]):
                for z in a["paragraphs"]:
                    if re.search(pat,z["text"],re.I):
                        candidates.append({"url":z["url"],"field":"linked article candidate","scope":a["scope"]+" / "+z["section"],"quote":z["text"]})
            if candidates:
                x["evidence"]=(x["evidence"]+candidates[:4])[:12];x["reason"]="已找到关联论文候选证据；尚未完成结局/模型及队列范围的语义核验，保留Unknown。"
                x["evidence_level"]="candidate"
    return items
