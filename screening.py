"""Availability-first online screening. No raw spectra saved or quality ranking."""
import argparse
import csv
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path

from pipeline_v1 import collect, evaluate, audit_factors
from accuracy_v11 import audit_matrices
from dashboard_report import e, link, page, csvsafe
from screening_view import project, render_compact
from research import read_framework
from presence import assess_presence,totals,dimensions,present
from v1_article_presence import article_presence,merge_presence

VERSION="v1.6.0-lcms-presence-screening"
BASE="https://www.metabolomicsworkbench.org"
DEMOS=["ST002773","ST001430","ST002351","ST002331","ST000763","ST002081"]
STATES={"reported":"已报告","verified":"已核查","absent":"明确无","unknown":"未知","not_applicable":"不适用"}
LABELS={"population":"人群描述","participants":"研究人数","matrix":"样本基质","sampling":"采样时间/条件","followup":"随访或重复采样","instrument":"仪器型号","column":"色谱柱","ms1":"MS1/全扫描描述","ms2":"MS/MS采集描述","fragmentation":"碎裂条件","raw_listing":"原始数据登记","raw_format":"原始文件格式","raw_access":"原始文件实际访问","raw_ms2":"实际MS2谱图","mapping":"样本-文件映射字段","factor":"样本/分组元数据","processed":"数值测量表","relative":"相对信号单位","absolute":"绝对浓度/校准证据","qc":"混合QC描述/标签","blank":"空白样本描述","annotation":"化学鉴定证据","outcome":"健康结局测量描述"}


def profile(sid,records,logs,summary,factors,matrices,framework=None):
    url=BASE+"/data/DRCCMetadata.php?Mode=Study&StudyID="+sid
    rest=BASE+"/rest/study/study_id/"+sid+"/"
    rows={x["id"]:x for x in evaluate(records)}
    def values(field):
        return list(dict.fromkeys(r["text"] for r in records if r["field"]==field))
    def field(field):
        rr=[r for r in records if r["field"]==field]
        return {"status":"reported" if rr else "unknown","value":" | ".join(values(field)) if rr else None,
                "evidence":[{"url":r["url"],"field":r["field"],"quote":r["text"][:500],"scope":r.get("scope")} for r in rr[:8]]}
    def check(ident):
        r=rows[ident]
        st={"yes":"reported","no":"absent","unknown":"unknown","na":"not_applicable"}[r["status"]]
        return {"status":st,"value":None,"evidence":r["evidence"][:8],"reason":r["reason"]}
    def combine(ids):
        items=[check(i) for i in ids]
        found=[r for r in items if r["status"]=="reported"]
        return {"status":"reported" if found else "unknown","value":None,
                "evidence":[e for r in found for e in r["evidence"]][:8]}
    def unknown(reason):
        return {"status":"unknown","value":None,"reason":reason,"evidence":[]}
    def computed(status,value,source,scope):
        return {"status":status,"value":value,"evidence":[{"url":source,"field":"online audit","quote":value,"scope":scope}]}
    resources={
        "population":check("A2.1"),"participants":field("total subjects"),"matrix":field("sample type"),
        "sampling":check("B2.1"),"followup":combine(["A4.1","A5.1"]),"instrument":field("ms_instrument_name"),
        "column":field("column_name"),"ms1":check("C4.1"),"ms2":check("C5.1"),"fragmentation":check("C5.2"),
        "raw_listing":check("F1.1"),"raw_format":field("raw data file type(s)"),
        "raw_access":unknown("未进行原始文件下载或权限验证；登记不等于可访问。"),
        "raw_ms2":unknown("尚未解析原始谱图；方法描述不等于实际谱图。"),
        "mapping":unknown("未完成字段核查"),"factor":unknown("未读取样本/分组元数据"),
        "processed":unknown("未核实数值测量表"),"relative":unknown("未确认相对信号单位"),
        "absolute":unknown("需要校准/标准品与定量依据，单位本身不足"),
        "qc":check("D1.1"),"blank":check("D2.1"),"annotation":combine(["E1.1","E2.1","E3.1"]),"outcome":check("H1.1")}
    if resources["participants"]["status"]=="unknown" and rows["A3.1"]["status"]=="yes":
        resources["participants"]=check("A3.1")
        resources["participants"]["value"]="; ".join(x["match"] for x in rows["A3.1"]["evidence"][:3])
    if resources["matrix"]["status"]=="unknown":resources["matrix"]=field("sample source")
    units=values("units")
    if units and rows["E4.2"]["status"]=="no":
        resources["relative"]=field("units")
        # This is about the deposited units, not all measurements in the parent cohort.
        resources["absolute"]={"status":"absent","value":"已报告的分析单位为相对信号，不是绝对浓度",
                               "evidence":rows["E4.2"]["evidence"][:8],"reason":"仅限已取得的分析项目单位"}
    elif units:
        resources["absolute"]["value"]="单位: "+" | ".join(units)+"；尚未核实绝对校准"
        resources["absolute"]["evidence"]=field("units")["evidence"]
    counts=factors.get("counts",{})
    if factors.get("status")=="ok":
        n=counts.get("rows",0); mapped=counts.get("nonempty_raw_mapping_fields",0)
        resources["factor"]=computed("verified",f"{n} 条样本/分组记录",factors["url"],"仅公开元数据字段")
        mapping_status="verified" if factors.get("mapping_status")=="yes" else "absent" if n and mapped==0 and counts.get("expected_repository_sample_count")==n else "unknown"
        resources["mapping"]=computed(mapping_status,f"{mapped}/{n} 条非空映射字段",factors["url"],"不验证原始文件实际访问或映射准确性")
        if counts.get("explicit_pooled_qc_labels",0)>0:
            resources["qc"]=computed("verified",f"{counts['explicit_pooled_qc_labels']} 条明确混合QC标签",factors["url"],"标签存在性，不评价QC性能")
    computed_m=[m for m in matrices if m.get("status")=="computed"]
    if computed_m:
        resources["processed"]={"status":"verified","value":"; ".join(f"{m['analysis_id']}: {m['rows']} × {m['features']}" for m in computed_m),
            "evidence":[{"url":m["url"],"field":"datatable","quote":f"{m['rows']} sample rows × {m['features']} features; IDs reconciled","scope":m["scope"]} for m in computed_m]}
    elif matrices:
        resources["processed"]["reason"]="; ".join(str(m.get("analysis_id",""))+" "+str(m.get("status")) for m in matrices)
        resources["processed"]["evidence"]=[{"url":m["url"],"field":"datatable","quote":m.get("reason") or m.get("status"),"scope":"接口探测结果，不代表数据不存在"} for m in matrices if m.get("url")]
    def gate(field,pattern):
        vals=values(field)
        return "unknown" if not vals else "pass" if all(re.search(pattern,v,re.I) for v in vals) else "fail"
    gates={"human":gate("species",r"^(homo sapiens|human)$"),"blood":gate("sample source",r"\b(blood|serum|plasma)\b"),"lcms":gate("analysis_type",r"LC[- ]?MS")}
    eligibility="out_of_scope" if "fail" in gates.values() else "in_scope" if all(v=="pass" for v in gates.values()) else "review"
    # Capabilities are independent, never infer raw-readiness from a listing.
    capabilities=[
        {"name":"研究画像/样本信息整理","state":"ready" if summary else "unknown","reason":"已读取并验证研究摘要" if summary else "未确认研究摘要"},
        {"name":"样本分组与记录核查","state":"ready" if factors.get("status")=="ok" else "unknown","reason":resources["factor"].get("value") or "尚未取得分组表"},
        {"name":"测量表描述统计","state":"ready" if computed_m else "unknown","reason":resources["processed"].get("value") or "未取得可解析数值矩阵"},
        {"name":"混合QC精密度统计","state":"ready" if any(m.get("qc_median_rsd_percent") is not None for m in computed_m) else "unknown","reason":"已计算QC RSD" if any(m.get("qc_median_rsd_percent") is not None for m in computed_m) else "需要匹配的QC标签及足量数值"},
        {"name":"原始MS1/MS2重新处理","state":"unknown","reason":"需要实际取得文件、格式兼容及谱图解析"},
        {"name":"绝对浓度暴露地图","state":"blocked" if resources["absolute"]["status"]=="absent" else "unknown","reason":resources["absolute"].get("value") or "尚未核实绝对定量及跨队列可比性"},
    ]
    # All ready claims apply to present processing only, not scientific suitability.
    ready=[x["name"] for x in capabilities if x["state"]=="ready"]
    pending=[x["name"] for x in capabilities if x["state"]=="unknown"]
    p={"study_id":sid,"title":summary.get("study_title") or "Study title not verified",
            "study_url":url,"summary_url":rest+"summary","analysis_url":rest+"analysis","factors_url":rest+"factors",
            "species":values("species"),"analysis_type":values("analysis_type"),"sample_count":summary.get("number_of_samples"),
            "population_excerpt":next(iter(values("collection summary")),next(iter(values("study summary")),""))[:650],
            "population_url":url,"units":units,"license":values("license"),"gates":gates,"eligibility":eligibility,
            "resources":resources,"capabilities":capabilities,"ready":ready,"pending":pending,
            "factor_audit":factors,"matrix_audit":matrices,"fetch_log":logs,
            "original_indicators":[]}
    if framework:
        p["original_indicators"]=assess_presence(framework,records,p,list(rows.values()))
        p["availability"]=totals(p["original_indicators"]);p["dimensions"]=dimensions(p["original_indicators"])
    return p


def apply_basic_presence(p,records):
    """V1: basic information presence plus explicit LC-MS platform requirement."""
    fields={"species":("研究对象",("species",)),
            "matrix":("样本基质",("sample type","sample source")),
            "platform":("检测平台",("analysis_type",))}
    basics={}
    placeholders={"unspecified","not specified","not provided","not known","unidentified","other","tbd","n.a.","null","nan","n / a"}
    for key,(label,names) in fields.items():
        ev=[]
        for r in records:
            if r.get("field") not in names:continue
            text=str(r.get("text") or "").strip()
            if not present(text) or text.casefold() in placeholders or not r.get("url"):continue
            ev.append({"field":r["field"],"quote":text,"url":r["url"],"scope":r.get("scope")})
        basics[key]={"label":label,"score":int(bool(ev)),"values":list(dict.fromkeys(x["quote"] for x in ev)),"evidence":ev[:12],
                     "reason":"找到明确字段；不限制其具体类型。" if ev else "本次未识别到对应信息，不代表数据不存在。"}
    found=sum(x["score"] for x in basics.values())
    p["legacy_scope_gates"]=p["gates"].copy()
    p["screening_policy"]="basic_presence_lcms"
    p["basic_presence"]=basics
    p["basic_found"]=found
    p["basic_missing"]=[k for k,v in basics.items() if not v["score"]]
    pattern=r"(?<![A-Za-z0-9])(?:LC|UPLC|HPLC|UHPLC)\s*[-–—/]?\s*MS(?:\b|(?=\d))|\bliquid chromatography\s*[-–—/]?\s*(?:coupled (?:with|to)\s+)?(?:tandem\s+)?mass spectrometry\b"
    matched=[ev for ev in basics["platform"]["evidence"] if re.search(pattern,ev["quote"],re.I) and not re.search(r"\b(?:not|no|without|non[- ]?)\s*LC[- ]?MS\b",ev["quote"],re.I)]
    p["lcms_gate"]={"status":"pass" if matched else "fail" if basics["platform"]["score"] else "unknown",
                   "evidence":matched,
                   "reason":"已识别至少一个LC-MS分析平台" if matched else "已找到平台信息，但未识别到LC-MS" if basics["platform"]["score"] else "本次未找到检测平台"}
    p["basic_screening_result"]="pass" if found==len(basics) and matched else "not_found" if found<len(basics) else "platform_mismatch"
    p["gates"]={k:"pass" if v["score"] else "fail" for k,v in basics.items()}
    p["gates"]["platform"]="pass" if matched else "fail"
    p["eligibility"]="in_scope" if p["basic_screening_result"]=="pass" else "out_of_scope"
    return p


def inspect_study(sid,fetcher=None,do_matrices=True,framework=None):
    if fetcher is None:
        records,logs,summary=collect(sid)
        factors=audit_factors(sid,summary.get("number_of_samples"))
        matrices=audit_matrices(sid,records) if do_matrices else []
    else:
        records,logs,summary=collect(sid,fetcher)
        factors=audit_factors(sid,summary.get("number_of_samples"),fetcher)
        matrices=audit_matrices(sid,records,fetcher) if do_matrices else []
    p=profile(sid,records,logs,summary,factors,matrices,framework)
    if framework and fetcher is None and summary:
        evidence,follow=article_presence(sid,summary.get("study_title"),records)
        p["publication_audit"]=follow
        p["fetch_log"]+=follow.get("attempts",[])
        merge_presence(p["original_indicators"],evidence,follow)
        p["availability"]=totals(p["original_indicators"]);p["dimensions"]=dimensions(p["original_indicators"])
    return apply_basic_presence(p,records)


def status_html(x):
    st=x["status"]; c="yes" if st in ("verified","reported") else "no" if st=="absent" else "unknown"
    return f'<span class="status {c}">{e(STATES.get(st,st))}</span>'+("<br>"+e(x["value"]) if x.get("value") else "")


def resource_cell(x):
    out=status_html(x)
    if x.get("reason"):out+='<br><small>'+e(x["reason"])+'</small>'
    if x.get("evidence"):
        out+='<details><summary>证据 / 来源</summary>'+''.join('<p>'+link(a.get("url"),a.get("field") or "来源 ↗")+'<blockquote>'+e(a.get("quote"))+'</blockquote><small>'+e(a.get("scope"))+'</small></p>' for a in x["evidence"])+'</details>'
    return out


def render(report,stem):
    if report.get("framework"):return render_compact(report,stem)
    studies=report["studies"]
    ready=sum(s["eligibility"]=="in_scope" for s in studies)
    numeric=sum(s["resources"]["processed"]["status"]=="verified" for s in studies)
    raw=sum(s["resources"]["raw_listing"]["status"]=="reported" for s in studies)
    content=f'<section class="panel"><h2>筛选概览</h2><div class="grid"><div class="metric"><small>数据集</small><strong>{len(studies)}</strong></div><div class="metric"><small>符合人群 / 血液 / LC-MS 初筛</small><strong>{ready}</strong></div><div class="metric"><small>已核实数值测量表</small><strong>{numeric}</strong></div><div class="metric"><small>登记原始数据（非访问验证）</small><strong>{raw}</strong></div></div><p class="note">这里判断有什么、当前能处理什么；不对质量排名。已报告与实际核查分开，未知不等于没有。<br>样本记录数不是参与者人数；一个 Study ID 是一个数据集，不一定是完整母队列。</p><div class="toolbar"><a class="btn secondary" href="{e(stem)}.csv" download>筛选表 CSV</a><a class="btn secondary" href="{e(stem)}.xlsx" download>Excel</a><a class="btn secondary" href="{e(stem)}.json" download>JSON</a><button id="print-report" class="secondary">打印 / 保存 PDF</button></div></section>'
    content+='<section class="panel"><h2>数据集清单 · 筛选与对比</h2><div class="toolbar"><label for="scope-filter">准入范围</label><select id="scope-filter"><option value="">全部</option><option value="in_scope">符合初筛</option><option value="out_of_scope">范围之外</option><option value="review">待确认</option></select><label for="data-filter">数值测量表</label><select id="data-filter"><option value="">全部</option><option value="verified">已核查</option><option value="unknown">尚未核实</option></select><label for="ms2-filter">MS/MS采集描述</label><select id="ms2-filter"><option value="">全部</option><option value="reported">已报告</option><option value="unknown">未知</option></select><input id="screen-search" type="text" placeholder="搜索研究名称、ID、仪器、样本…"></div><small id="screen-count"></small><div class="scroll"><table id="screen-table"><thead><tr><th>数据集 / 原始链接</th><th>人群 / 样本</th><th>平台 / 单位</th><th>资源可用性</th><th>现在能做</th><th>尚需确认 / 限制</th><th>筛选结论</th></tr></thead><tbody>'
    for s in studies:
        sid=s["study_id"];r=s["resources"];eligible=s["eligibility"]
        badge={"in_scope":"符合初筛","out_of_scope":"范围之外","review":"待确认"}[eligible]
        c="yes" if eligible=="in_scope" else "no" if eligible=="out_of_scope" else "unknown"
        source=link(s["study_url"],sid+" ↗")+"<br>"+e(s["title"])+"<br>"+f'<a href="#detail-{e(sid)}">资源详情 ↓</a>'
        pop=e(" | ".join(s["species"]))+"<br>"+e(r["matrix"].get("value") or "基质未知")+"<br>样本记录: "+e(s.get("sample_count") or "未知")+"<br>人数: "+e(r["participants"].get("value") or "未知")
        platform=e(" | ".join(s["analysis_type"]))+"<br>"+e(r["instrument"].get("value") or "仪器未知")+"<br><small>"+e(" | ".join(s["units"]) or "单位未知")+"</small>"
        resources="<br>".join(e(LABELS[k])+": "+status_html(r[k]) for k in ("raw_listing","ms2","processed","mapping"))
        can="<br>".join(e(v) for v in s["ready"]) or "暂无已验证处理能力"
        limit="<br>".join(e(x["name"])+": "+e(x["reason"]) for x in s["capabilities"] if x["state"]!="ready")
        content+=f'<tr data-eligibility="{eligible}" data-processed="{r["processed"]["status"]}" data-ms2="{r["ms2"]["status"]}"><td>{source}</td><td>{pop}</td><td>{platform}</td><td>{resources}</td><td>{can}</td><td>{limit}</td><td><span class="status {c}">{badge}</span><br><small>{e(s["gates"])}</small></td></tr>'
    content+='</tbody></table></div></section>'
    content+='<section class="panel"><h2>资源矩阵</h2><p class="muted">横向比较资源是否报告或已实际核查。展开任意单元格查阅原始证据和数据入口。</p><div class="scroll"><table><thead><tr><th>资源</th>'+''.join('<th>'+link(s["study_url"],s["study_id"])+'</th>' for s in studies)+'</tr></thead><tbody>'
    for key,label in LABELS.items():
        content+='<tr><td>'+e(label)+'</td>'+''.join('<td>'+resource_cell(s["resources"][key])+'</td>' for s in studies)+'</tr>'
    content+='</tbody></table></div></section>'
    for s in studies:
        sid=s["study_id"]
        content+=f'<section class="panel" id="detail-{e(sid)}"><h2>{link(s["study_url"],sid)} · {e(s["title"])}</h2><p>{link(s["study_url"],"数据库原始研究及下载入口")} · {link(s["summary_url"],"研究摘要 API")} · {link(s["analysis_url"],"分析方法 API")} · {link(s["factors_url"],"样本分组 API")}</p><blockquote>{e(s["population_excerpt"] or "无已获取的人群描述")}</blockquote><p class="muted">许可证：{e(" | ".join(s["license"]) or "未知")}（标签不等于授权确认）</p><h3>处理能力及限制</h3><ul>'
        for x in s["capabilities"]:
            content+='<li><b>'+e(x["name"])+'</b> · '+e({"ready":"当前可做","unknown":"待核实","blocked":"当前单位不适用"}[x["state"]])+' — '+e(x["reason"])+'</li>'
        content+='</ul><h3>在线测量表核查</h3>'
        for m in s["matrix_audit"]:
            content+='<p>'+link(m.get("url"),m.get("analysis_id") or "分析项目")+' · '+e(m.get("status"))+' · '+e(m.get("reason") or (f'{m.get("rows")} 行 × {m.get("features")} 特征' if m.get("status")=="computed" else ""))+'</p>'
        content+='</section>'
    script="""
function filter(){let n=0;const a=document.getElementById('scope-filter').value,b=document.getElementById('data-filter').value,c=document.getElementById('ms2-filter').value,q=document.getElementById('screen-search').value.toLowerCase().trim();for(const r of document.querySelectorAll('#screen-table tbody tr')){const ok=(!a||r.dataset.eligibility===a)&&(!b||r.dataset.processed===b)&&(!c||r.dataset.ms2===c)&&r.textContent.toLowerCase().includes(q);r.hidden=!ok;if(ok)n++;}document.getElementById('screen-count').textContent='显示 '+n+' 个数据集';}['scope-filter','data-filter','ms2-filter'].forEach(id=>document.getElementById(id).addEventListener('change',filter));document.getElementById('screen-search').addEventListener('input',filter);document.getElementById('print-report').onclick=()=>window.print();filter();
"""
    return page("队列数据资源筛选工作台",content,script,"<p>Availability-first · 数据集画像 / 资源证据 / 可执行处理 / 原始入口</p>")


def export(report,path):
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    path=Path(path)
    if any(path.with_suffix(ext).exists() for ext in (".json",".html",".csv",".xlsx")):raise FileExistsError("Choose a new output name")
    path.parent.mkdir(parents=True,exist_ok=True)
    headers=["Study ID","Title","Study URL","Eligibility","Species","Sample matrix","Repository samples","Participant count","Platform","Instrument","Units","Raw listing","Raw format","Raw access","MS2 report","Raw MS2","Mapping","Processed matrix","Ready","Pending","License"]
    data=[]
    for s in report["studies"]:
        r=s["resources"]
        def val(k):return STATES[r[k]["status"]]+(" | "+str(r[k]["value"]) if r[k].get("value") else "")
        data.append([s["study_id"],s["title"],s["study_url"],s["eligibility"]," | ".join(s["species"]),r["matrix"].get("value"),s["sample_count"],r["participants"].get("value")," | ".join(s["analysis_type"]),r["instrument"].get("value")," | ".join(s["units"]),val("raw_listing"),val("raw_format"),val("raw_access"),val("ms2"),val("raw_ms2"),val("mapping"),val("processed"),"; ".join(s["ready"]),"; ".join(s["pending"])," | ".join(s["license"])])
    if report.get("version","").startswith(("v1.5","v1.6")):
        headers+=["Basic information found","Study object (1/0)","Sample matrix (1/0)","Detection platform (1/0)","Basic screening result","Missing basic fields"]
        if report.get("version","").startswith("v1.6"):headers+=["LC-MS requirement","LC-MS reason"]
        for row,s in zip(data,report["studies"]):
            row+=[s["basic_found"]]+[s["basic_presence"][k]["score"] for k in ("species","matrix","platform")]+[s.get("basic_screening_result", "pass" if s["basic_found"]==3 else "not_found"),"; ".join(s.get("basic_missing",[]))]
            if report.get("version","").startswith("v1.6"):row += [s["lcms_gate"]["status"],s["lcms_gate"]["reason"]]
    with path.with_suffix(".csv").open("x",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f);w.writerow(headers);w.writerows([[csvsafe(v) for v in row] for row in data])
    w=Workbook();sh=w.active;sh.title="Screening";sh.append(headers)
    for row in data:
        sh.append(row);c=sh.cell(sh.max_row,3);c.hyperlink=row[2];c.style="Hyperlink"
    if report.get("version","").startswith(("v1.5","v1.6")):
        basic=w.create_sheet("Basic presence")
        basic.append(["Study ID","Basic field","Presence (1/0)","Value","Reason","Source URL"])
        for study in report["studies"]:
            for k,v in study["basic_presence"].items():
                for ev in v["evidence"] or [{}]:
                    basic.append([study["study_id"],v["label"],v["score"],ev.get("quote"),v["reason"],ev.get("url")])
                    if ev.get("url"):basic.cell(basic.max_row,6).hyperlink=ev["url"];basic.cell(basic.max_row,6).style="Hyperlink"
        if report.get("version","").startswith("v1.6"):
            for study in report["studies"]:
                v=study["lcms_gate"]
                for ev in v["evidence"] or [{}]:
                    basic.append([study["study_id"],"LC-MS requirement",int(v["status"]=="pass"),ev.get("quote"),v["reason"],ev.get("url")])
                    if ev.get("url"):basic.cell(basic.max_row,6).hyperlink=ev["url"];basic.cell(basic.max_row,6).style="Hyperlink"
    rr=w.create_sheet("Resources");rr.append(["Study ID","Resource","Status","Value","Reason","Evidence URL","Evidence scope","Quote"])
    for s in report["studies"]:
        for k,r in s["resources"].items():
            for ev in r.get("evidence") or [{}]:
                rr.append([s["study_id"],LABELS[k],STATES[r["status"]],r.get("value"),r.get("reason"),ev.get("url"),ev.get("scope"),ev.get("quote")])
                if ev.get("url"):c=rr.cell(rr.max_row,6);c.hyperlink=ev["url"];c.style="Hyperlink"
    cc=w.create_sheet("Processing");cc.append(["Study ID","Capability","State","Reason","Study URL"])
    for s in report["studies"]:
        for c in s["capabilities"]:
            cc.append([s["study_id"],c["name"],c["state"],c["reason"],s["study_url"]])
            x=cc.cell(cc.max_row,5);x.hyperlink=s["study_url"];x.style="Hyperlink"
    if report.get("framework"):
        original=w.create_sheet("38 original indicators")
        original.append(["Study ID","ID","Dimension","Original indicator","Presence (1/0)","Reason for 0","Source URL","Evidence"])
        for study in report["studies"]:
            for item in study["original_indicators"]:
                ev=item["evidence"][0] if item["evidence"] else {}
                original.append([study["study_id"],item["id"],item["dimension"],item["name"],item.get("score",item["state"]),item.get("zero_reason") or ("deferred" if item["deferred"] else ""),ev.get("url"),ev.get("quote")])
                if ev.get("url"):c=original.cell(original.max_row,7);c.hyperlink=ev["url"];c.style="Hyperlink"
    if report.get("framework") and report.get("version","").startswith(("v1.3","v1.4","v1.5","v1.6")):
        from presence import add_matrix_sheet
        add_matrix_sheet(w,report)
        d=w.create_sheet("A-H dimensions");d.append(["Study ID","Dimension","Original name","1 Found","0 Not found","Total","Presence %"])
        for study in report["studies"]:
            for item in study["dimensions"]:
                d.append([study["study_id"],item["id"],item["name"],item["counts"]["1"],item["counts"]["0"],item["total"],item["coverage"]])
    for sheet in w:
        for c in sheet[1]:c.fill=PatternFill("solid",fgColor="244A70");c.font=Font(color="FFFFFF",bold=True)
        sheet.freeze_panes="B2";sheet.auto_filter.ref=sheet.dimensions
        for col in sheet.columns:sheet.column_dimensions[col[0].column_letter].width=22 if col[0].column<3 else 38
        for row in sheet.iter_rows(min_row=2):
            for c in row:
                if isinstance(c.value,str):c.data_type="s"
                c.alignment=Alignment(wrap_text=True,vertical="top")
            sheet.row_dimensions[row[0].row].height=48
    w.save(path.with_suffix(".xlsx"))
    path.with_suffix(".html").write_text(render(report,path.stem),encoding="utf8")
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    return path.with_suffix(".html")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--studies",nargs="+",default=DEMOS)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--metadata-only",action="store_true")
    p.add_argument("--framework",type=Path,default=Path(__file__).resolve().parent/"inputs/framework_sheet2_snapshot.xlsx")
    a=p.parse_args()
    ids=list(dict.fromkeys(a.studies))
    if not 1<=len(ids)<=10 or any(not re.fullmatch(r"ST\d{6}",x) for x in ids) or a.out.suffix!=".json":p.error("1-10 Study IDs and a new .json path required")
    framework,_=read_framework(a.framework)
    from v1_rules import RULES
    if len(framework)!=38 or {r["id"] for r in framework}!={r[0].split(".")[0] for r in RULES}:p.error("Framework must match the 38 original indicator IDs")
    start=time.monotonic()
    # Two concurrent studies, each with bounded endpoint concurrency.
    with ThreadPoolExecutor(max_workers=2) as pool:
        studies=[]
        for s in pool.map(lambda sid:inspect_study(sid,do_matrices=not a.metadata_only,framework=framework),ids):
            studies.append(s)
            print(s["study_id"],json.dumps({"eligibility":s["eligibility"],"processed":s["resources"]["processed"]["status"],"ready":s["ready"]},ensure_ascii=False),flush=True)
    report={"version":VERSION,"created_at":datetime.now(timezone.utc).isoformat(),"elapsed_seconds":round(time.monotonic()-start,3),"studies":studies,"framework":framework,
            "limitations":["Basic screening passes if study object and specimen matrix are identified and at least one LC-MS platform is explicitly reported; other types not restricted. Binary indicator presence only; 0 means not found in this run, not scientific quality","No raw spectra accessed or downloaded","No full matrix or individual factor records saved","Only provided Study IDs screened; no global discovery; accession-linked article evidence reported separately, no raw-file validation"]}
    print("Saved",export(report,a.out),"seconds",report["elapsed_seconds"],flush=True)


if __name__=="__main__":main()
