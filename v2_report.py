"""V2 offline-capable HTML and structured reports. Only verified facts receive 1/0."""
import csv,json,re
from pathlib import Path
from collections import Counter
from dashboard_report import e,link,page,csvsafe
from v2_discovery import SOURCES
from screening_view import eligibility_chart
from v2_dimensions import dimension_summary

STATES={"1":"yes","0":"no","Unknown":"unknown","N/A":"na"}
GATES={"human":"人体","blood":"血液/血浆/血清","lcms":"LC-MS","ms2":"MS2采集描述","absolute":"绝对定量"}
REPOS={"workbench":"Workbench","metabolights":"MetaboLights","massive":"GNPS/MassIVE","doi":"DOI仓储","biostudies":"BioStudies","ega":"EGA","dbgap":"dbGaP"}
LEVEL={"primary_metadata":"原库元数据核查","catalog":"仅检索线索","error":"核查失败"}
ELIG={"in_scope":"通过","out_of_scope":"未通过","review":"待确认"}
def tag(v,kind="unknown"):return f'<span class="status {kind}">{e(v)}</span>'
def state(v):return tag(v,STATES.get(v,"unknown"))
def gate(v):return tag({"pass":"通过","fail":"未通过","unknown":"待确认"}.get(v,v),{"pass":"yes","fail":"no"}.get(v,"unknown"))
def qtype(s):
    return " / ".join(s.get("units",[])) or "未知"
def coverage(s):
    a=s.get("availability",{});v=a.get("coverage")
    return "—" if v is None else f"{v:.1f}%"
def title(s):
    return s.get("title") or s["study_id"]
def detail_evidence(items):
    if not items:return '<p class="muted">暂无足够证据；未知不等于不存在。</p>'
    return ''.join('<div class="evidence"><small>'+e(x.get("field"))+' · '+e(x.get("scope"))+'</small><blockquote>'+e(x.get("quote"))+'</blockquote>'+link(x.get("url"),"原始证据 ↗")+'</div>' for x in items)
CSS="""<style>
:root{--accent:#176c64}.hero-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}.overview-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}.stat{padding:12px;background:#f5f9fa;border-radius:9px;border:1px solid #dce5e9}.stat strong{display:block;font-size:27px;line-height:1.2}.stat small{color:#5d737c}.nav{display:flex;gap:7px;margin:16px 0;border-bottom:1px solid #dce5e9}.nav button{color:#506873;background:white;border-radius:7px 7px 0 0;border-bottom:3px solid transparent}.nav button.active{border-color:var(--accent);color:var(--accent)}.elig-head{display:flex;align-items:center;justify-content:space-between}.elig-head h2{margin:0}.elig-chart{display:flex;gap:20px;align-items:center;flex-wrap:wrap;margin:8px 0}.elig-chart svg{width:140px;height:140px;flex:0 0 140px}.elig-legend-list{flex:1;display:grid;gap:6px;min-width:185px}.elig-legend{display:grid;grid-template-columns:12px 1fr auto 54px;align-items:center;text-align:left;gap:8px;background:#fff;border:1px solid #dce5e9;color:#263b44;border-radius:6px;padding:8px}.elig-dot{width:10px;height:10px;border-radius:2px}.detailbtn,.smallbtn{color:#176c64;background:#fff;border:1px solid #dce5e9;padding:4px 8px;font-size:12px}.elig-legend[aria-pressed=true]{border-color:#176c64;background:#eff8f5}.source-row{display:grid;grid-template-columns:minmax(120px,1fr) 1fr 38px;align-items:center;gap:8px;margin:10px 0}.source-track{height:10px;background:#edf1f3;border-radius:4px;overflow:hidden}.source-track span{display:block;height:100%;background:#498e84}.scroll{max-height:600px}.wide-title{min-width:240px;max-width:370px}.wide-title .truncate{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}.matrix td:not(:nth-child(-n+2)){text-align:center}.matrix th{white-space:nowrap}.matrix .cell{padding:2px;background:none}.matrix .cell:hover{outline:1px solid #176c64}.dim{background:#eaf2f3!important;font-weight:700}.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px}.fact{padding:12px;background:#f5f9fa;border-radius:8px}.fact b{display:block}.evidence{border-bottom:1px solid #dce5e9;padding:6px 0}.compact td{padding:9px 10px}.indicator{border-bottom:1px solid #dce5e9;padding:7px 0}.meter{display:flex;height:14px;overflow:hidden;border-radius:5px;background:#edf1f3;margin:6px 0}.meter span{height:100%}.mono{font-size:12px}.toolbar input{min-width:160px}.coverage-note{font-size:12px;color:#607780}.source-links{font-size:12px}.status.na{background:#f2e9d7;color:#7d6a42}@media(max-width:900px){.hero-grid{grid-template-columns:1fr}.overview-grid{grid-template-columns:repeat(2,1fr)}}@media print{.nav,.toolbar{display:none}}
.dimcell{width:100%;min-width:70px;background:#fff;color:#34525e;border:1px solid #dce5e9;padding:5px 7px;font-size:12px;text-align:center}.dimcell .meter{height:6px;margin:4px 0 0}.dimdetail .meter{min-width:110px}.dimdetail td{vertical-align:middle}.dimdetail td:last-child{max-width:320px}</style>"""
def dims(s):
    return s.get("dimensions") or dimension_summary(s["original_indicators"])
def dim_bar(d):
    c=d["counts"];n=d["total"] or 1
    return '<div class="meter" aria-label="'+e(" / ".join(k+": "+str(c[k]) for k in (("1","0") if d.get("assessment")=="presence" else ("1","0","Unknown","N/A"))))+'">'+''.join(f'<span style="width:{100*c[k]/n:.2f}%;background:{color}"></span>' for k,color in (("1","#328575"),("0","#BFC5CC" if d.get("assessment")=="presence" else "#B74949"),("Unknown","#BFC5CC"),("N/A","#D6C4A5")))+'</div>'
def dimension_overview(studies):
    if not studies:return '<p class="muted">没有候选记录。</p>'
    first=dims(studies[0])
    body='<h3>八维度证据覆盖矩阵</h3><p class="muted">每格显示已确认(1或0)/适用项数。G待定，不计算覆盖率。不同维度不相加、不排名。</p><div class="scroll"><table id="dimension-summary"><thead><tr><th>数据集</th>'+''.join(f'<th title="{e(d["name"])}">{e(d["id"]+" "+d["short"])}</th>' for d in first)+'</tr></thead><tbody>'
    for j,s in enumerate(studies):
        body+='<tr><td>'+link(s["study_url"],s["study_id"])+'</td>'
        for d in dims(s):
            c=d["counts"];label="待定" if d["assessment"]=="deferred" else "N/A" if not d["applicable"] else f'{d["known"]}/{d["applicable"]}'
            note="；".join(k+": "+str(c[k]) for k in ("1","0","Unknown","N/A"))
            body+=f'<td><button class="dimcell" data-dim-target="{j}" data-dim="{e(d["id"])}" title="{e(note)}">{e(label)}{dim_bar(d)}</button></td>'
        body+='</tr>'
    return body+'</tbody></table></div><p class="coverage-note">绿色 1 · 红色 0 · 灰色 Unknown · 米色 N/A；比例仅表示证据确认程度。</p>'
def individual_dimensions(s):
    body='<h3>分维度评价</h3><p class="muted">各维度分别统计，不生成综合质量分。点击维度查看该组原指标。</p><table class="dimdetail"><thead><tr><th>维度</th><th>状态分布</th><th>已确认 / 适用</th><th>评价范围</th></tr></thead><tbody>'
    for d in dims(s):
        c=d["counts"];label="待定" if d["assessment"]=="deferred" else f'{d["known"]}/{d["applicable"]}' if d["applicable"] else "N/A"
        body+=f'<tr><td><b>{e(d["id"]+" "+d["short"])}</b></td><td>{dim_bar(d)}<small>1:{c["1"]} · 0:{c["0"]} · Unknown:{c["Unknown"]} · N/A:{c["N/A"]}</small></td><td>{e(label)}</td><td><small>{e(d["focus"])}；{e(d["limit"])}</small></td></tr>'
    return body+'</tbody></table>'
def render(report,stem):
    if str(report.get("version","")).startswith(("v2.2","v2.3")):
        from v22_report_view import report_view
        return report_view(report,stem)
    ss=report["studies"];fw=report["framework"];logs=report["sources"];n=len(ss);required=report["required"]
    verified=sum(s["verification_level"]=="primary_metadata" for s in ss);numeric=sum(s["resources"]["processed"]["status"]=="verified" for s in ss)
    ok=sum(x["status"]=="ok" for x in logs)
    body=CSS+'<div class="compact"><section class="panel"><h2>本次检索</h2><p><b>'+e(report["query"])+'</b> · '+e(" / ".join(GATES[k] for k in required))+' · 每来源最多 '+e(report["limit_per_source"])+' 条候选</p><div class="overview-grid">'
    for name,v in [("去重候选",n),("检索成功来源",f"{ok}/{len(logs)}"),("原库元数据核查",verified),("数值表已核查",numeric)]:
        body+=f'<div class="stat"><small>{name}</small><strong>{e(v)}</strong></div>'
    chart=eligibility_chart(ss)
    rule_text="本次必要条件："+ " / ".join(GATES[k] for k in required)+"。所有必要条件均通过才通过；任一明确不满足则未通过；其余待确认。MS2采集描述不等于原始谱图验证。"
    chart=re.sub(r'<details class="elig-rules">.*?</details>',lambda m:'<details class="elig-rules"><summary>本次初筛标准</summary><p>'+e(rule_text)+'</p></details>',chart,count=1)
    body+='</div><small>运行 '+e(report["elapsed_seconds"])+' 秒 · 精确编号/DOI去重，未合并同名队列。</small></section><div class="hero-grid">'+chart+'<section class="panel"><h2>来源覆盖</h2><p class="muted">本次有界检索，各来源不是互斥集合。</p>'
    mx=max([x.get("selected",0) for x in logs]+[1])
    for x in logs:
        k=x["source"];v=x.get("selected",0)
        body+=f'<div class="source-row"><span>{e(SOURCES[k][0])}<br><small>{e("已响应" if x["status"]=="ok" else "失败")}</small></span><div class="source-track"><span style="width:{100*v/mx:.1f}%"></span></div><b>{v}</b></div>'
    body+='<details><summary>来源状态与检索范围</summary>'+''.join(f'<p>{e(SOURCES[x["source"]][0])} · {e(x["status"])} · 返回总数 {e(x.get("reported_hits","未知"))} · 当前响应匹配 {e(x.get("matched_in_response","未知"))} · {link(x.get("url"),"查询入口")}<br><small>{e(x.get("reason",""))}</small></p>' for x in logs)+'</details></section></div>'
    body+='<nav class="nav"><button data-tab="overview" class="active">01 筛选结果</button><button data-tab="matrix">02 分维度评价</button><button data-tab="detail">03 数据集报告</button></nav>'
    body+='<section class="panel tab" id="tab-overview"><h2>数据集清单</h2><div class="toolbar"><select id="scope-filter"><option value="">全部初筛状态</option><option value="in_scope">通过</option><option value="out_of_scope">未通过</option><option value="review">待确认</option></select><select id="repo-filter"><option value="">全部仓储</option>'+''.join(f'<option value="{e(k)}">{e(REPOS.get(k,k))}</option>' for k in sorted({s["repository"] for s in ss}))+'</select><select id="data-filter"><option value="">全部数值表</option><option value="verified">数值表已核查</option><option value="unknown">数值表未知</option></select><select id="ms2-filter"><option value="">全部MS2</option><option value="pass">有采集描述</option><option value="unknown">未确认</option><option value="fail">明确未采集</option></select><input id="screen-search" type="text" placeholder="搜索编号 / 研究 / 匹配词"><small id="screen-count"></small></div><div class="scroll"><table id="screen-table"><thead><tr><th>数据集 / 原始链接</th><th>来源及核查</th><th>样本 / 记录数</th><th>定量 / MS2</th><th>当前可处理</th><th>分维度</th><th>初筛</th></tr></thead><tbody>'
    for j,s in enumerate(ss):
        sid=s["study_id"];r=s["resources"];el=s["eligibility"];reasons="；".join(GATES[k]+("不符合" if s["gates"][k]=="fail" else "待确认") for k in required if s["gates"][k]!="pass")
        keys=" / ".join(s["discovery"].get("matched_terms",[])) or "索引/手动候选，词项未核实"
        repo=REPOS.get(s["repository"],s["repository"])
        body+=f'<tr data-eligibility="{e(el)}" data-repo="{e(s["repository"])}" data-processed="{e(r["processed"]["status"])}" data-ms2="{e(s["gates"]["ms2"])}"><td class="wide-title"><b>{link(s["study_url"],sid+" ↗")}</b><div class="truncate">{e(title(s))}</div><small>匹配：{e(keys)}</small><br><button class="smallbtn" data-target="{j}">详情</button></td><td>{e(repo)}<br>{tag(LEVEL[s["verification_level"]],"yes" if s["verification_level"]=="primary_metadata" else "unknown")}{("<br>"+tag("受控目录")) if s.get("access_type")=="controlled_catalog" else ""}</td><td>{e(r["matrix"].get("value") or "未知")}<br><small>记录 {e(s.get("sample_count") or "未知")}</small></td><td>{e(qtype(s))}<br>{gate(s["gates"]["ms2"])}</td><td>{e("、".join(s["ready"]) or "待核实")}<br><small>原始谱图未验证</small></td><td><button class="smallbtn" data-target="{j}">A–H 详情</button></td><td>{tag(ELIG[el],"yes" if el=="in_scope" else "no" if el=="out_of_scope" else "unknown")}<br><small>{e(reasons)}</small></td></tr>'
    body+='</tbody></table></div><p class="coverage-note">各维度单独判断，详见分维度评价；不使用跨维度总分。来源列表/关键词命中不等于原始数据可访问。</p></section>'
    body+='<section class="panel tab" id="tab-matrix" hidden><h2>原始38项指标</h2>'+dimension_overview(ss)+'<h3>逐项证据矩阵</h3><div class="toolbar"><select id="dimension-filter"><option value="">全部8个维度</option>'+''.join(f'<option value="{e(dim)}">{e(dim)}</option>' for dim in dict.fromkeys(f["dimension"] for f in fw))+'</select><small>1 已确认存在 · 0 明确不存在 · Unknown 证据不足 · N/A 不适用。点击单元格看操作条件和证据。</small></div><div class="scroll"><table class="matrix" id="matrix"><thead><tr><th>ID</th><th>原指标</th>'+''.join('<th>'+link(s["study_url"],s["study_id"])+'</th>' for s in ss)+'</tr></thead><tbody>'
    maps=[{x["id"]:x for x in s["original_indicators"]} for s in ss];prev=None
    for f in fw:
        dim=f["dimension"];i=f["id"]
        if dim!=prev:body+=f'<tr class="dim" data-dimension="{e(dim)}"><td colspan="{n+2}">{e(i[0]+" · "+dim)}</td></tr>';prev=dim
        body+=f'<tr data-dimension="{e(dim)}" data-original="{e(i)}"><td>{e(i)}</td><td>{e(f["question"])}</td>'
        for j,m in enumerate(maps):
            x=m[i];body+=f'<td><button class="cell" data-target="{j}" data-indicator="{e(i)}">{state(x["status"])}</button></td>'
        body+='</tr>'
    body+='</tbody></table></div><p class="coverage-note">G1–G6 暂不作整合判断；其他维度的1/0只表示明示的资源或报告条件，不是科学质量合格。</p></section>'
    body+='<section class="panel tab" id="tab-detail" hidden><h2>单数据集报告</h2><div class="toolbar"><select id="detail-study">'+''.join(f'<option value="{j}">{e(s["study_id"]+" — "+title(s))}</option>' for j,s in enumerate(ss))+'</select></div>'
    for j,s in enumerate(ss):
        r=s["resources"];a=s["availability"];c=a["counts"];total=len(fw)
        body+=f'<article data-detail="{j}" {"hidden" if j else ""}><h3>{e(title(s))}</h3><p>{link(s["study_url"],"原始数据集 ↗")} · {e(LEVEL[s["verification_level"]])}</p><div class="facts">'
        for k,v in [("研究人数",r["participants"].get("value")),("样本基质",r["matrix"].get("value")),("仪器",r["instrument"].get("value")),("原始格式",r["raw_format"].get("value")),("数值表",r["processed"].get("value")),("原始文件访问",r["raw_access"]["status"]),("单位",qtype(s))]:
            body+=f'<div class="fact"><small>{e(k)}</small><b>{e(v or "未知")}</b></div>'
        body+='</div><p>'+ ' · '.join(GATES[k]+": "+gate(s["gates"][k]) for k in required)+'</p>'+individual_dimensions(s)+'<h3>当前处理能力</h3>'
        for x in s["capabilities"]:body+='<p><b>'+e(x["name"])+'</b> · '+tag({"ready":"可做","unknown":"待核实","blocked":"不适用"}.get(x["state"],x["state"]),"yes" if x["state"]=="ready" else "unknown")+' '+e(x["reason"])+'</p>'
        body+='<h3>38项原始指标及证据</h3>'
        for x in s["original_indicators"]:
            body+=f'<details class="indicator" data-indicator-detail="{e(x["id"])}"><summary>{e(x["id"]+" "+x["name"])} · {state(x["status"])}</summary><p><b>本阶段判据：</b>{e(x["criterion"])}</p><p>{e(x["reason"])}</p><p class="coverage-note">证据类型：{e(x.get("evidence_level","legacy"))} · {e(x.get("scientific_limit","仅评价资源可用性"))}</p>{detail_evidence(x["evidence"])}</details>'
        body+='<details><summary>来源与技术核查记录</summary><p>'+e(s["discovery"].get("description"))+'</p>'+''.join('<p>'+link(u,"检索来源 ↗")+'</p>' for u in s["discovery"].get("source_urls",[]))
        for x in s["fetch_log"]+s["matrix_audit"]:body+='<p>'+link(x.get("url"),x.get("analysis_id") or "数据接口 ↗")+' · '+e(x.get("status"))+' '+e(x.get("reason") or x.get("error"))+'</p>'
        if s.get('file_inventory'):body+='<p>文件清单格式（未下载）：'+e(s['file_inventory'])+'</p>'
        if s['discovery'].get('related_versions'):body+='<p>关联版本 DOI：'+' · '.join(link('https://doi.org/'+i,i) for i in s['discovery']['related_versions'])+'</p>'
        body+='</details></article>'
    body+='</section><section class="panel"><div class="toolbar">'+''.join(f'<a href="{e(stem+ext)}" download>{name}</a>' for ext,name in [(".xlsx","Excel"),(".csv","CSV"),(".json","JSON")])+'<button class="smallbtn" id="print-report">打印当前页</button></div><details><summary>范围和限制</summary><ul>'+''.join('<li>'+e(x)+'</li>' for x in report["limitations"])+'</ul></details></section></div>'
    js="""
const q=s=>document.querySelector(s), all=s=>[...document.querySelectorAll(s)], detail=q('#detail-study');
function showTab(n){all('[data-tab]').forEach(b=>b.classList.toggle('active',b.dataset.tab===n));all('.tab').forEach(x=>x.hidden=x.id!=='tab-'+n)}
function showStudy(){all('[data-detail]').forEach(x=>x.hidden=x.dataset.detail!==detail.value)}
all('[data-tab]').forEach(b=>b.onclick=()=>showTab(b.dataset.tab));detail.onchange=showStudy;
all('[data-target]').forEach(b=>b.onclick=()=>{detail.value=b.dataset.target;showStudy();showTab('detail');let a=all('[data-detail]').find(x=>x.dataset.detail===detail.value);if(!a)return;all('[data-indicator-detail]').forEach(d=>d.open=false);let d=[...a.querySelectorAll('[data-indicator-detail]')].find(x=>x.dataset.indicatorDetail===b.dataset.indicator);if(d){d.open=true;d.scrollIntoView({block:'center'})}else q('#tab-detail').scrollIntoView({block:'start'})});
all('[data-dim-target]').forEach(b=>b.onclick=()=>{detail.value=b.dataset.dimTarget;showStudy();showTab('detail');const a=all('[data-detail]').find(x=>x.dataset.detail===detail.value);if(!a)return;let first=null;for(const d of a.querySelectorAll('[data-indicator-detail]')){d.open=d.dataset.indicatorDetail.startsWith(b.dataset.dim);if(d.open&&!first)first=d}if(first)first.scrollIntoView({block:'start'})});
function filter(){const v=id=>q('#'+id).value,a=v('scope-filter'),b=v('repo-filter'),c=v('data-filter'),d=v('ms2-filter'),t=v('screen-search').toLowerCase().trim();let n=0;all('#screen-table tbody tr').forEach(r=>{r.hidden=!((!a||r.dataset.eligibility===a)&&(!b||r.dataset.repo===b)&&(!c||r.dataset.processed===c)&&(!d||r.dataset.ms2===d)&&r.textContent.toLowerCase().includes(t));if(!r.hidden)n++});q('#screen-count').textContent='显示 '+n+' 个数据集';all('[data-elig-filter]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.eligFilter===a)))}
['scope-filter','repo-filter','data-filter','ms2-filter'].forEach(id=>q('#'+id).onchange=filter);q('#screen-search').oninput=filter;
all('[data-elig-filter]').forEach(b=>b.onclick=()=>{q('#scope-filter').value=b.dataset.eligFilter;['repo-filter','data-filter','ms2-filter','screen-search'].forEach(id=>q('#'+id).value='');showTab('overview');filter();q('#tab-overview').scrollIntoView({block:'start'})});
q('#dimension-filter').onchange=function(){all('#matrix [data-dimension]').forEach(r=>r.hidden=!!this.value&&r.dataset.dimension!==this.value)};q('#print-report').onclick=()=>window.print();filter();showStudy();
"""
    return page("AutoResearch V2 · 跨库发现与筛选",body,js,"<p>研究需求 → 多来源发现 → 数据可用性 → 原始指标证据</p>")
def export(report,path):
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    path=Path(path)
    if path.suffix!=".json" or any(path.with_suffix(x).exists() for x in (".json",".html",".xlsx",".csv")):raise FileExistsError("Use a new JSON output stem")
    path.parent.mkdir(parents=True,exist_ok=True);ss=report["studies"]
    heads=["Study ID","Repository","Title","Source URL","Verification","Eligibility","Samples","Matrix","Units","MS2","Numeric table","Dimension information found / total","Matched terms","Current processing"]
    data=[[s["study_id"],s["repository"],title(s),s["study_url"],s["verification_level"],s["eligibility"],s.get("sample_count"),s["resources"]["matrix"].get("value"),qtype(s),s["gates"]["ms2"],s["resources"]["processed"]["status"],"; ".join(d["id"]+":"+("deferred" if d["assessment"]=="deferred" else str(d["known"])+"/"+str(d["applicable"])) for d in dims(s)),"; ".join(s["discovery"].get("matched_terms",[])),"; ".join(s["ready"])] for s in ss]
    with path.with_suffix(".csv").open("x",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f);w.writerow(heads);w.writerows([[csvsafe(v) for v in row] for row in data])
    w=Workbook();sh=w.active;sh.title="Screening";sh.append(heads)
    for row in data:sh.append(row);sh.cell(sh.max_row,4).hyperlink=row[3];sh.cell(sh.max_row,4).style="Hyperlink"
    sh2=w.create_sheet("38 indicators");sh2.append(["Study ID","ID","Dimension","Original name","Operational condition","Status","Presence value","Reason","Evidence URL","Evidence","Zero reason"])
    for s in ss:
        for r in s["original_indicators"]:
            v=r["evidence"][0] if r["evidence"] else {}
            sh2.append([s["study_id"],r["id"],r["dimension"],r["name"],r["criterion"],r["status"],r["score"],r["reason"],v.get("url"),v.get("quote"),r.get("zero_reason")])
            if v.get("url"):sh2.cell(sh2.max_row,9).hyperlink=v["url"];sh2.cell(sh2.max_row,9).style="Hyperlink"
    dimsheet=w.create_sheet("A-H dimensions")
    binary=report["version"].startswith("v2.3")
    if binary:
        dimsheet.append(["Study ID","Dimension","Original name","1 Found","0 Not found","Total","Presence %","Limit"])
        for study in ss:
            for d in dims(study):
                c=d["counts"];dimsheet.append([study["study_id"],d["id"],d["name"],c["1"],c["0"],d["total"],d["coverage"],d["limit"]])
    else:
        dimsheet.append(["Study ID","Dimension","Original name","1","0","Unknown","N/A","Applicable","Confirmed","Coverage %","Assessment","Limit"])
        for study in ss:
            for d in dims(study):
                c=d["counts"];dimsheet.append([study["study_id"],d["id"],d["name"],c["1"],c["0"],c["Unknown"],c["N/A"],d["applicable"],d["known"],d["coverage"],d["assessment"],d["limit"]])
    sh3=w.create_sheet("Source audit");sh3.append(["Source","Status","Reported hits","Matched in response","Selected","URL","Reason"])
    for x in report["sources"]:sh3.append([x.get(k) for k in ("source","status","reported_hits","matched_in_response","selected","url","reason")])
    if str(report.get("version","")).startswith(("v2.2","v2.3")):
        evsheet=w.create_sheet("Evidence and links")
        evsheet.append(["Study ID","Indicator","Status","Evidence level","Field","Scope","Source URL","Quote"])
        for study in ss:
            for item in study["original_indicators"]:
                for v in item["evidence"]:
                    evsheet.append([study["study_id"],item["id"],item["status"],item.get("evidence_level"),v.get("field"),v.get("scope"),v.get("url"),v.get("quote")])
                    if v.get("url"):evsheet.cell(evsheet.max_row,7).hyperlink=v["url"];evsheet.cell(evsheet.max_row,7).style="Hyperlink"
            for v in study.get("linked_datasets",[])+study.get("linked_articles",[]):
                evsheet.append([study["study_id"],"linked record",None,None,v.get("id") or v.get("doi"),v.get("scope") or v.get("relation"),v.get("url"),v.get("evidence") or v.get("title")])
                if v.get("url"):evsheet.cell(evsheet.max_row,7).hyperlink=v["url"];evsheet.cell(evsheet.max_row,7).style="Hyperlink"
        ms=w.create_sheet("Numeric audit")
        ms.append(["Study ID","Analysis","Status","Rows","Features","Missing %","Zero %","QC median RSD %","Scope","Source URL"])
        for study in ss:
            for m in study["matrix_audit"]:
                ms.append([study["study_id"]]+[m.get(k) for k in ("analysis_id","status","rows","features","missing_percent","zero_percent","qc_median_rsd_percent","scope","url")])
                if m.get("url"):ms.cell(ms.max_row,10).hyperlink=m["url"];ms.cell(ms.max_row,10).style="Hyperlink"
    if binary:
        from presence import add_matrix_sheet
        add_matrix_sheet(w,report)
    for sh in w:
        for c in sh[1]:c.fill=PatternFill("solid",fgColor="244A70");c.font=Font(bold=True,color="FFFFFF")
        sh.freeze_panes="B2";sh.auto_filter.ref=sh.dimensions
        for col in sh.columns:sh.column_dimensions[col[0].column_letter].width=22 if col[0].column<3 else 40
        for row in sh.iter_rows(min_row=2):
            for c in row:
                if isinstance(c.value,str):c.data_type="s"
                c.alignment=Alignment(wrap_text=True,vertical="top")
            sh.row_dimensions[row[0].row].height=45
    w.save(path.with_suffix(".xlsx"));path.with_suffix(".html").write_text(render(report,path.stem),encoding="utf8")
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    return path.with_suffix(".html")
