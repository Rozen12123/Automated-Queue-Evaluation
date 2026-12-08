"""Binary availability of indicator-related information, not criterion compliance."""
import re
from collections import Counter
from pipeline_v1 import evaluate
from accuracy_v11 import guard_positive

# At least one relevant fact is sufficient. No quality thresholds or AND requirements.
TOPICS={
"A1":"研究目的或问题","A2":"来源人群或纳入排除信息","A3":"参与者人数或分组人数（非样本记录数）","A4":"随访或失访信息","A5":"时间顺序或重复测量",
"B1":"样本基质","B2":"采样时间或条件","B3":"样本保存或前处理","B4":"样本追踪或异常处理",
"C1":"检测平台或仪器","C2":"色谱柱、分离或梯度信息","C3":"采集参数（离子模式、范围等）","C4":"MS1采集信息","C5":"MS/MS采集信息","C6":"批次、随机化或进样顺序信息",
"D1":"QC设计、QC样本或频率信息","D2":"空白或污染控制信息","D3":"精密度报告值或计算值","D4":"校准、漂移或稳定性相关信息","D5":"缺失信息、处理规则或计算值","D6":"校正、归一化或排除信息",
"E1":"特征或化学标识","E2":"鉴定等级或置信度信息","E3":"谱库或标准品信息","E4":"定量类型或测量尺度","E5":"检出限或定量限信息",
"F1":"数据入口、登记、访问条件或实际可读取资源","F2":"样本、变量、映射或单位信息","F3":"处理软件或分析流程",
"G1":"用于人群比较的人群描述","G2":"用于样本比较的基质或时间信息","G3":"用于化学身份比对的标识或鉴定依据","G4":"用于测量尺度比对的单位或定量类型","G5":"跨实验室或跨平台桥接信息","G6":"人群地理位置或外推边界信息",
"H1":"健康结局定义或测量信息","H2":"统计模型或多重检验信息","H3":"敏感性分析或验证信息"}
DIRECT={
"B1":("sample source","sample type"),
"B2":("collection summary",), # descriptive collection prose filtered below
"B3":("storage conditions","sampleprep summary"),
"C1":("analysis_type","ms_instrument_name"),"C2":("column_name","flow gradient","chromatography summary"),
"C3":("ion_mode",),"E4":("units",),"F1":("license",),"F2":("units",),"G4":("units",)}
# Explicit term/context matching on relevant fields, not just title or catalog snippet.
EXTRA={
"A2":(("collection summary","study summary"),r"\b(?:participants|patients|women|men|subjects|controls)\s+(?:were\s+)?(?:recruited|enrolled|included|selected|assigned)\b|\b(?:inclusion|exclusion) criteria\b"),
"A3":(("collection summary","study summary"),r"\b\d+\s+(?:uninfected |infected |healthy |postoperative )*(?:patients|participants|women|men|subjects|healthy controls)\b"),
"B2":(("collection summary",),r"\b(?:blood|plasma|serum|samples?)\b[^.;]{0,120}\b(?:drawn|collected|EDTA|fasting|weekly|venipuncture)\b"),
"D1":(("ms comments","sampleprep summary"),r"\b(?:QC|quality control)\s+samples?\b"),
"D5":(("ms comments","sampleprep summary"),r"\b(?:removed|excluded|filtered)\b[^.;]{0,100}\b(?:quantified|detected|missing)\b|\b(?:quantified|detected)\s+in\s+(?:less than|fewer than|at least)\s+\d+%"),
"E1":(("ms comments","study summary"),r"\bmass/charge ratio and retention time\b|\b(?:HMDB|KEGG|ChEBI|InChIKey|chemical name|metabolite name)s?\b"),
"E3":(("ms comments","study summary"),r"\b(?:spectral database|spectral library|authentic standard|reference standard|MS/MS spectral match)\w*\b"),
"G3":(("ms comments","study summary"),r"\b(?:HMDB|KEGG|ChEBI|InChIKey|chemical identifiers|metabolite identifiers|spectral library|authentic standards?)\b"),
"H1":(("collection summary","study summary","data analysis"),r"\b(?:gestational age|clinical outcome|disease status|diagnosis|cancer status)\b[^.;]{0,100}\b(?:measured|determined|estimated|confirmed|assessed|defined|ultrasound|recorded)\b|\b(?:ultrasound|clinical diagnosis|medical records)\b[^.;]{0,100}\b(?:gestational age|outcome|disease status|diagnosis)\b"),
"H2":(("ms comments","data analysis","study summary"),r"\b(?:regression|linear mixed model|random forest|false discovery rate|FDR|Bonferroni|Benjamini[-– ]Hochberg)\b"),
"H3":(("ms comments","data analysis","study summary"),r"\b(?:cross.validation|sensitivity analysis|independent validation|validation cohort|external validation|replication cohort)\b")}
RES={"A3":("participants",),"B1":("matrix",),"D1":("qc",),"F1":("raw_listing","factor","processed"),"F2":("factor","mapping","processed")}
MISSING={"","-","na","n/a","none","unknown","not available","not reported","not applicable","unspecified"}
def ev(r,quote=None):
    return {"url":r.get("url"),"field":r.get("field"),"scope":r.get("scope"),"quote":quote if quote is not None else r["text"][:500]}
def present(text):
    return bool(text and str(text).strip().lower() not in MISSING and not re.match(r"^(?:no |not |without |unavailable\b)",str(text).strip(),re.I))
def assess_presence(framework,records,p,atomic=None):
    rows=atomic if atomic is not None else evaluate(records)
    grouped={i:[] for i in TOPICS}
    negatives={i:[] for i in TOPICS}
    for r in rows:
        i=r["parent"]
        if i not in grouped or r["kind"]!="documentation":continue
        if r["status"]=="yes" and r["id"]!="C5.2":grouped[i]+=r["evidence"]
        elif r["status"]=="no":negatives[i]+=r["evidence"]
    for i,fields in DIRECT.items():
        for r in records:
            if r["field"] not in fields or not present(r["text"]):continue
            if i=="B2":continue
            grouped[i].append(ev(r))
    for i,(fields,pattern) in EXTRA.items():
        for r in records:
            if r["field"] not in fields:continue
            for m in re.finditer(pattern,r["text"],re.I):
                if not guard_positive(r["field"],r["text"],m,i+".1"):
                    grouped[i].append(ev(r,r["text"][max(0,m.start()-80):min(len(r["text"]),m.end()+110)]));break
    for i,keys in RES.items():
        for k in keys:
            x=p.get("resources",{}).get(k,{})
            if x.get("status") in ("reported","verified"):grouped[i]+=x.get("evidence",[])
    for i,k in (("D3","qc_median_rsd_percent"),("D5","missing_percent")):
        for m in p.get("matrix_audit",[]):
            if m.get("status")=="computed" and m.get(k) is not None:
                grouped[i].append({"url":m["url"],"field":k,"quote":str(m[k])+"%","scope":m["scope"]})
    # G1/G2/G4 are availability of comparison inputs, never comparability judgments.
    grouped["G1"]+=grouped["A2"]
    grouped["G2"]+=grouped["B1"]+grouped["B2"]+grouped["A5"]
    grouped["G4"]+=grouped["E4"]
    # Specific paper-level facts: verified repository-declared DOI, not an inference
    # that all deposited samples share the same clinical protocol.
    for a in p.get("linked_articles",[]):
        if not a.get("doi") or not str(a.get("scope","")).startswith("repository-declared publication"):continue
        for z in a.get("paragraphs",[]):
            t=z.get("text","")
            for i in ("H1","H2","H3"):
                pattern=EXTRA[i][1]
                m=re.search(pattern,t,re.I)
                if m and not guard_positive("article methods",t,m,i+".1"):
                    grouped[i].append({"url":z["url"],"field":"linked article","scope":a["scope"]+" / "+z["section"],"quote":t[max(0,m.start()-100):m.end()+150]})
    for i in ("C4","C5"):
        pat=r"\b(?:MS/MS|MS2|tandem mass spectra)\s+(?:spectra\s+)?(?:were |was )?not (?:acquired|collected)\b|\bno MS/MS (?:spectra|data) (?:were |was )?(?:acquired|collected)\b" if i=="C5" else r"\b(?:MS1|full scan)\s+(?:data\s+)?(?:were |was )?not (?:acquired|collected)\b"
        for r in records:
            if r["field"]=="ms comments" and re.search(pat,r["text"],re.I):negatives[i].append(ev(r))
        # Conservative when explicit acquisition absence conflicts with heuristic hits.
        if negatives[i]:grouped[i]=[]
    nmr=bool(p.get("analysis_type")) and all(re.fullmatch(r"NMR(?: spectroscopy)?",v,re.I) for v in p["analysis_type"])
    out=[]
    for f in framework:
        i=f["id"];seen=set();evidence=[]
        for x in grouped[i]:
            key=(x.get("url"),x.get("quote"),x.get("scope"))
            if x.get("url") and x.get("quote") and key not in seen:evidence.append(x);seen.add(key)
        if nmr and i in ("C4","C5"):
            evidence=[];reason="该研究为NMR，本次未取得该质谱信息；记0，不是质量判断。";zero="not_applicable"
        elif evidence:
            reason="找到至少一项对应信息；不检查完整性、科学要求或质量。";zero=None
            if i[0]=="G":reason+=" 仅表示可用于后续整合的信息存在，不表示已完成跨队列比较。"
        elif negatives[i]:
            reason="当前来源明确报告未提供对应数据，或采集描述冲突；记0。";zero="explicit_negative_or_conflict"
        else:
            reason="本次检索未找到对应信息；不代表客观不存在。";zero="not_found"
            if any(x.get("status")=="error" for x in p.get("fetch_log",[])):zero="not_found_with_access_errors";reason+=" 存在访问/解析失败，见日志。"
        score=int(bool(evidence));status=str(score)
        out.append({"id":i,"dimension":f["dimension"],"name":f["question"],"criterion":"是否找到"+TOPICS[i],"state":status,"status":status,"score":score,"reason":reason,
                    "zero_reason":zero,"evidence_level":"found" if score else "not_found","evidence":(evidence or negatives[i])[:12],"facts":[],"deferred":False,
                    "scientific_limit":"仅信息存在性筛选，不评价是否达标、质量或可比性。"})
    return out

def dimensions(items):
    from v2_dimensions import DIMENSIONS
    out=[]
    for k,(short,focus,limit) in DIMENSIONS.items():
        rr=[x for x in items if x["id"][0]==k];n=len(rr);one=sum(x["score"] for x in rr)
        out.append({"id":k,"name":rr[0]["dimension"] if rr else short,"short":short,"focus":focus,"limit":"仅统计找到对应信息的项目，不评价质量或可比性。",
          "counts":{"1":one,"0":n-one,"Unknown":0,"N/A":0},"total":n,"applicable":n,"known":one,"found":one,"coverage":round(one/n*100,1) if n else None,"assessment":"presence"})
    return out

def totals(items):
    n=len(items);found=sum(x["score"] for x in items)
    return {"counts":{"1":found,"0":n-found},"found":found,"total":n,"coverage":round(found/n*100,1) if n else None,"known_only":None}

def add_matrix_sheet(w,report):
    """Wide numerical 1/0 table, in original framework order."""
    sheet=w.create_sheet("1-0 matrix")
    fw=report["framework"]
    sheet.append(["Study ID","Found","Not found","Presence %"]+[f["id"]+" "+f["question"] for f in fw])
    for study in report["studies"]:
        by={x["id"]:x["score"] for x in study["original_indicators"]}
        a=totals(study["original_indicators"])
        sheet.append([study["study_id"],a["found"],a["counts"]["0"],a["coverage"]]+[by[f["id"]] for f in fw])
