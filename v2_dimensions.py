"""V2.1 dimension-specific availability checks. No scientific quality score."""
import re
from collections import Counter
from accuracy_v11 import guard_positive

DIMENSIONS={
"A":("人群与研究设计","人群、设计、人数及时间信息","不证明样本量充分或因果有效"),
"B":("样本与前处理","样本基质、采集、保存与追踪","不证明样本保存质量或无偏"),
"C":("检测与采集","检测方法、MS1/MS2采集描述","不证明原始谱图完整或可处理"),
"D":("QC与实际表现","QC方案、实际统计值及处理规则","不使用未批准阈值判定质量"),
"E":("鉴定与定量","鉴定证据、测量尺度与边界","不证明结构鉴定正确或绝对定量可靠"),
"F":("访问与复用","入口、权限条件、字典、处理流程","不证明原始数据已下载或流程复现"),
"G":("跨队列整合","桥接及地理信息保留为候选证据","整合标准待定，暂不评价、不计分"),
"H":("健康结局","结局、统计方法及验证报告","不证明关联可靠或因果关系")}

def evidence(r,m=None):
    return {"url":r["url"],"field":r["field"],"scope":r.get("scope"),
            "quote":r["text"] if m is None else r["text"][max(0,m.start()-80):min(len(r["text"]),m.end()+100)]}

def find(records,fields,pattern,guard=True,ident=""):
    ev=[]
    for r in records:
        if r["field"] not in fields:continue
        for m in re.finditer(pattern,r["text"],re.I):
            if guard and guard_positive(r["field"],r["text"],m,ident):continue
            ev.append(evidence(r,m))
    return ev

# Actual measured statistics, not thresholds for filtering/acceptance.
RSD=r"\b(?:median|mean|average)\s+(?:QC\s+)?(?:RSD|CV|relative standard deviation|coefficient of variation)\b[^.;]{0,110}?\b(?:was|were|of|=|:)\s*(?:approximately\s*)?\d+(?:\.\d+)?\s*%|\b(?:QC|quality control)\b[^.;]{0,80}?\b(?:RSD|CV|relative standard deviation|coefficient of variation)\b\s*(?:was|were|=|:)\s*\d+(?:\.\d+)?\s*%"
MISSING=r"\b(?:overall |median |mean )?(?:missingness|missing (?:value|data) (?:rate|percentage|proportion)|proportion of missing values)\s*(?:was|were|=|:)\s*\d+(?:\.\d+)?\s*%"
THRESHOLD=r"\b(?:cutoff|threshold|criterion|criteria|acceptance|filtered|excluded|removed|greater than|less than)\b|[<>]\s*\d"
MS1=r"\b(?:full[- ](?:MS[- ])?scan|full MS[- ]scan|MS1 scan(?: range)?|MS1 (?:data|spectra))\b"
MS2=r"\b(?:MS/MS|MS2|tandem mass spectrometr\w*)\s+(?:(?:data|spectra|scans)\s+)?(?:of [^.;]{1,55}?\s+)?(?:were |was )?(?:acquired|collected|recorded|performed)\b|\b(?:acquired|collected|recorded)\b[^.;]{0,45}\b(?:MS/MS|MS2)\s+(?:data|spectra|scans)\b"
NEGMS={"C4":r"\b(?:MS1|full scan)\s+(?:(?:data|spectra|scans)\s+)?(?:were |was )?not (?:acquired|collected|recorded)\b",
"C5":r"\b(?:MS/MS|MS2|tandem mass spectra)\s+(?:(?:spectra|data|scans)\s+)?(?:were |was )?not (?:acquired|collected|recorded)\b|\bno (?:MS/MS|MS2) (?:spectra|data|scans) (?:were |was )?(?:acquired|collected|recorded)\b"}
OTHER=r"\b(?:previous|prior study|other stud(?:y|ies)|published study|future|may|might|could|would|planned)\b"
UNIT=r"^(?:(?:(?:normalized|relative|raw)\s+)?peak\s+(?:area|intensity)(?:\s+normalized)?|normalized intensity|relative (?:intensity|abundance)|arbitrary units?|a\.?u\.?|(?:[fpnumµμ]?mol|[fpmnuµμ]?g)\s*/\s*(?:[munµμ]?l|[munµμ]?g)|[fpnumµμ]?M|(?:[fpnumµμ]?mol|[fpmnuµμ]?g)\s+(?:[munµμ]?l|[munµμ]?g)[−-]1)$"
METHODS=("ms comments",)
def apply_checks(items,records,p):
    """Tighten key criteria without changing original indicator identities."""
    analysis=[r for r in records if r["field"]=="analysis_type"]
    modes=[r["text"] for r in analysis]
    nmr=bool(modes) and all(re.fullmatch(r"NMR(?: spectroscopy)?",x,re.I) for x in modes)
    no_lc=bool(modes) and all(re.fullmatch(r"NMR(?: spectroscopy)?|MS\(Dir\. Inf\.\)|direct infusion(?: MS)?",x,re.I) for x in modes)
    def setrow(x,status,criterion,reason,ev,level=None):
        x.update(status=status,score=int(status) if status in ("1","0") else None,criterion=criterion,reason=reason,evidence=ev[:12])
        x["evidence_level"]=level or ("reported" if status in ("1","0","N/A") else "unresolved")
    for x in items:
        i=x["id"];d=i[0];x["dimension_id"]=d
        x["evaluation_scope"]="跨队列比较待定" if d=="G" else "资源/报告可用性"
        x["scientific_limit"]=DIMENSIONS[d][2]
        x["evidence_level"]="reported" if x["status"] in ("1","0","N/A") else "unresolved"
        if i=="A3":
            ev=find(records,("total subjects",),r"^[1-9]\d*$")
            ev+=find(records,("collection summary",),r"\b(?:a )?total of [1-9]\d* (?:women|men|participants|subjects)\b[^.;]{0,100}\b(?:assigned|included|enrolled|recruited|analy[sz]ed)\b")
            setrow(x,"1" if ev else "Unknown","报告与本次研究相关的参与者人数，而非样本记录数或母队列规模","人数信息存在；样本量是否适配须按研究目标另行判断。" if ev else "参与者人数及适用范围尚未确认。",ev)
        elif i=="B1":
            ev=find(records,("sample type","sample source"),r"\b(?:plasma|serum|whole blood|urine|saliva|feces|stool|tissue|myocardium|liver|brain|hair)\b")
            setrow(x,"1" if ev else "Unknown","明确具体样本基质（如血浆、血清、全血）；仅Blood不能区分","已报告基质；不代表样本合格。" if ev else "没有足够具体的基质描述。",ev)
        elif i=="C1":
            ev=find(records,("ms_instrument_name",),r"^(?!unknown$|none$|not applicable$|N/A$|mass spectrometry$|LC-MS$|MS$)\S.+")
            ev+=find(records,METHODS,r"\b(?:Orbitrap\s+Exploris\s+\d+|Q\s*Exactive(?:\s+(?:Plus|HF-X|HF))?|TripleTOF\s*\d+\+?|QTRAP\s*\d+|Bruker\s+DRX\s*\d+|(?:Agilent|Waters|Shimadzu|Thermo)\s+\d{3,5}\s+(?:QTOF|Q-TOF|Orbitrap))\b")
            setrow(x,"1" if ev else "Unknown","报告具体检测仪器型号（不限定为MS）","明确型号已报告；不代表仪器性能。" if ev else "具体型号未核实。",ev)
        elif (i=="C2" and no_lc) or (i in ("C3","C4","C5") and nmr):
            # C2 refers to chromatographic separation for the present LC-MS use case.
            setrow(x,"N/A",x["criterion"],"明确平台不适用本项色谱或质谱采集条件。",[evidence(r) for r in analysis])
        elif i in ("C4","C5"):
            pos=find(records,METHODS,MS1 if i=="C4" else MS2,ident=i+".1")
            neg=[]
            for r in records:
                if r["field"] not in METHODS:continue
                for m in re.finditer(NEGMS[i],r["text"],re.I):
                    if not re.search(OTHER,r["text"][max(0,m.start()-100):m.end()+80],re.I):neg.append(evidence(r,m))
            scopes={r.get("scope") for r in analysis if r.get("scope")}
            nscopes={r.get("scope") for r in neg}
            # A scoped negative cannot establish study-wide absence across other assays.
            absent=bool(neg) and (not scopes or scopes.issubset(nscopes)) and not pos
            status="Unknown" if pos and neg else "1" if pos else "0" if absent else "Unknown"
            setrow(x,status,"明确报告相应MS1/全扫描或MS/MS采集；允许部分样本但需标明范围",
                   "采集方法报告存在；实际原始谱图未验证。" if status=="1" else "明确报告未采集且范围充分。" if status=="0" else "采集证据不足、冲突或仅部分分析明确否定。",pos+neg)
        elif i in ("D3","D5"):
            k="qc_median_rsd_percent" if i=="D3" else "missing_percent"
            ev=[]
            for m in p.get("matrix_audit",[]):
                if m.get("status")=="computed" and m.get(k) is not None:
                    ev.append({"url":m["url"],"field":k,"quote":f"{m['analysis_id']}: {m[k]}%","scope":m["scope"]})
            reported=[]
            for r in records:
                if r["field"] not in ("ms comments","sampleprep summary","abstract"):continue
                for m in re.finditer(RSD if i=="D3" else MISSING,r["text"],re.I):
                    context=r["text"][max(0,m.start()-55):m.end()+65]
                    if re.search(THRESHOLD,context,re.I) or guard_positive(r["field"],r["text"],m,i+".1"):continue
                    # RSD has to be QC-specific.
                    if i=="D3" and not re.search(r"\b(?:QC|quality control)\b",context,re.I):continue
                    reported.append(evidence(r,m))
            criterion="实际QC精密度统计值明确报告或计算（不是过滤/验收阈值）" if i=="D3" else "实际缺失率明确报告或计算（不是过滤阈值；零值另计）"
            setrow(x,"1" if ev or reported else "Unknown",criterion,"已获得实际描述性统计；不代表质量达标。" if ev or reported else "只描述过滤规则或未获得实际统计，不能确认实际表现。",ev+reported,"computed" if ev else "reported" if reported else "unresolved")
        elif i=="E4":
            ev=find(records,("units",),UNIT)
            # An explicitly described measurement scale also qualifies, not a mere concentration unit.
            setrow(x,"1" if ev else "Unknown","明确报告可解释的信号尺度或测量单位；绝对定量独立核验","测量类型可辨识，不证明校准或定量可信度。" if ev else "测量尺度尚未核实。",ev)
        elif i=="E5":
            ev=find(records,METHODS+("abstract",),r"\b(?:LOD|LOQ|limit of detection|limit of quantification)\b[^.;]{0,70}?\d+(?:\.\d+)?\s*(?:[fpnumµμ]?mol|[fpmnuµμ]?g|[fpnumµμ]?M|ppm|ppb)\b")
            setrow(x,"1" if ev else "Unknown","实际LOD/LOQ数值及单位明确报告","已报告数值；不验证实际检测能力。" if ev else "仅关键词或缺少数值/单位。",ev)
        elif i=="F1":
            ev=find(records,("license",),r"^(?!unknown$|none$|not reported$|N/A$|-?$)\S.+")
            actual=[r for r in p.get("fetch_log",[]) if r.get("status")=="ok" and r.get("scope")=="sample metadata only, no individual rows exported"]
            actual+= [{"url":m["url"],"scope":m["scope"]} for m in p.get("matrix_audit",[]) if m.get("status")=="computed"]
            f=p.get("factor_audit",{})
            if f.get("status")=="ok" and f.get("counts",{}).get("rows",0):actual.append({"url":f["url"],"scope":"public sample factor table"})
            verified=bool(ev and actual and p.get("verification_level")=="primary_metadata")
            for r in actual:ev.append({"url":r["url"],"scope":r.get("scope"),"field":"access audit","quote":"成功读取研究数据表或样本元数据"})
            setrow(x,"1" if verified else "Unknown","至少一种研究数据资源（含样本元数据）实际可读取，且报告使用条件标签","已读取相应资源并找到使用条件标签；不证明合法复用或原始谱图可访问。" if verified else "入口或许可证本身不证明实际数据可获取；受控访问另行确认。",ev,"computed" if verified else "unresolved")
        elif i=="F3":
            ev=find(records,METHODS+("data analysis",),r"\b(?:apLCMS|xMSanalyzer|Progenesis|Xcalibur|MassHunter|MZmine|XCMS|MSConvert|ProteoWizard|ACD/1D NMR Manager|Compound Discoverer|MS-DIAL)\b")
            setrow(x,"1" if ev else "Unknown","明确报告命名的处理软件或流程","已报告软件；不代表流程可复现。" if ev else "具名处理流程未确认。",ev)
        elif d=="G":
            # Descriptive geography and bridging evidence remain available, but do not
            # claim comparability until reference cohorts and standards are specified.
            setrow(x,"Unknown",x["criterion"]+"；不等于已完成整合评价","待指定比较对象和整合标准；相关线索保留，不计为可比性满足。",x["evidence"],"deferred")
    return items

def dimension_summary(items):
    out=[]
    for key,(short,focus,limit) in DIMENSIONS.items():
        rows=[x for x in items if x["id"][0]==key]
        counts={s:sum(x["status"]==s for x in rows) for s in ("1","0","Unknown","N/A")}
        n=len(rows);known=counts["1"]+counts["0"];applicable=n-counts["N/A"]
        out.append({"id":key,"name":rows[0]["dimension"] if rows else short,"short":short,"focus":focus,"limit":limit,
                    "counts":counts,"total":n,"applicable":applicable,"known":known,
                    "coverage":None if key=="G" or not applicable else round(known/applicable*100,1),
                    "assessment":"deferred" if key=="G" else "availability"})
    return out
