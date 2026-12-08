"""Compact availability-first view, preserving the user's original framework."""
from dashboard_report import e, link, page

MAP={"A2":("population",),"A3":("participants",),"A4":("followup",),"A5":("followup",),"B1":("matrix",),"B2":("sampling",),"C1":("instrument",),"C2":("column",),"C4":("ms1",),"C5":("ms2","fragmentation","raw_ms2"),"D1":("qc",),"D2":("blank",),"E1":("annotation",),"E4":("relative","absolute"),"F1":("raw_listing","raw_format","raw_access"),"F2":("factor","mapping","processed","relative"),"H1":("outcome",)}
DEFER=set("A3 D1 D2 D3 D4 D5 D6 E2 E3 E5 F1 F3 G1 G2 G3 G4 G5 G6 H1 H2 H3".split())
LABEL={"1":"1","0":"0","clue":"有线索","unknown":"未确认","deferred":"后续评价"}
STATE={"reported":"已报告","verified":"已核查","absent":"明确无","unknown":"未知","not_applicable":"不适用"}
ELIG={"in_scope":"符合初筛","out_of_scope":"范围之外","review":"待确认"}
RESOURCE={"population":"人群信息","participants":"人数","matrix":"样本基质","sampling":"采样条件","followup":"随访/重复采样","instrument":"仪器","column":"色谱柱","ms1":"MS1 描述","ms2":"MS2 描述","fragmentation":"碎裂条件","raw_listing":"原始数据登记","raw_format":"原始格式","raw_access":"原始文件访问","raw_ms2":"实际MS2","mapping":"文件映射","factor":"分组元数据","processed":"数值表","relative":"相对信号","absolute":"绝对浓度","qc":"混合QC","blank":"空白","annotation":"鉴定线索","outcome":"结局测量"}

def project(framework,rows,resources,matrices):
    out=[]
    for p in framework:
        ident=p["id"]; ev=[];facts=[];seen=set()
        def add(x):
            key=(x.get("url"),x.get("quote"),x.get("scope"))
            if x.get("quote") and key not in seen:ev.append(x);seen.add(key)
        for key in MAP.get(ident,()):
            r=resources.get(key,{})
            if r.get("status") in ("reported","verified","absent"):
                facts.append({"name":RESOURCE[key],"status":STATE[r["status"]],"value":r.get("value")})
                for x in r.get("evidence",[]):add(x)
        for r in rows.values():
            if r["parent"]==ident and r["kind"]=="documentation" and r["status"] in ("yes","no"):
                for x in r["evidence"]:add(x)
        if ident in ("D3","D5"):
            k="qc_median_rsd_percent" if ident=="D3" else "missing_percent"
            for m in matrices:
                if m.get("status")=="computed" and m.get(k) is not None:
                    v=f"{m['analysis_id']}: {m[k]}%"
                    facts.append({"name":k,"status":"已计算","value":v})
                    add({"url":m["url"],"field":k,"quote":v,"scope":m["scope"]})
        # Clues may include explicit absence; never a pass/fail for the parent.
        state="clue" if ev or facts else "deferred" if ident in DEFER else "unknown"
        reason={"clue":"有相关证据，不代表整个指标满足。","unknown":"本次未确认，不等于不存在。","deferred":"需质量阈值、实际数据或跨队列验证，本阶段不评分。"}[state]
        out.append({"id":ident,"dimension":p["dimension"],"name":p["question"],"state":state,"deferred":ident in DEFER,"facts":facts,"evidence":ev[:12],"reason":reason})
    return out

def badge(text,kind="unknown"):
    return f'<span class="status {kind}">{e(text)}</span>'

def eligibility_chart(studies,basic=False,require_lcms=False):
    groups=[("in_scope","通过","#328575"),("out_of_scope","未通过","#B74949"),("review","待确认","#A8B1BA")]
    if basic:groups=groups[:2]
    total=len(studies)
    counts={k:sum(x["eligibility"]==k for x in studies) for k,_,_ in groups}
    pct=lambda n:100*n/total if total else 0
    offset=0
    arcs=[]
    for k,label,color in groups:
        portion=pct(counts[k])
        if portion:
            arcs.append(f'<circle cx="80" cy="80" r="60" pathLength="100" fill="none" stroke="{color}" stroke-width="20" stroke-dasharray="{portion:.8f} {100-portion:.8f}" stroke-dashoffset="{-offset:.8f}" transform="rotate(-90 80 80)"/>')
        offset+=portion
    svg='<svg viewBox="0 0 160 160" role="img" aria-label="'+e(f'共{total}个数据集，通过{counts["in_scope"]}，未通过{counts["out_of_scope"]}，待确认{counts.get("review",0)}')+'"><circle cx="80" cy="80" r="60" fill="none" stroke="#eef1f3" stroke-width="20"/>'+''.join(arcs)+f'<text x="80" y="77" text-anchor="middle" font-size="27" font-weight="700" fill="#263b44">{pct(counts["in_scope"]):.1f}%</text><text x="80" y="98" text-anchor="middle" font-size="12" fill="#607780">通过率</text></svg>'
    legend=''.join(f'<button type="button" class="elig-legend" data-elig-filter="{k}" aria-pressed="false"><span class="elig-dot" style="background:{color}"></span><span>{label}</span><strong>{counts[k]}</strong><small>{pct(counts[k]):.1f}%</small></button>' for k,label,color in groups)
    rule=("研究对象、样本基质、检测平台三个基础字段均找到（3/3）即通过；缺任一项则本次未通过。不限人体、血液、LC-MS。通过不代表原始数据已获取或科学质量合格。" if basic else "人体（Homo sapiens / human） · 血液、血浆或血清 · LC-MS。三项均满足为通过；任一明确不满足为未通过；其余为待确认。MS2、定量类型和原始数据可访问性不是强制淘汰条件。该标准是当前暂定研究范围，不是科学质量评分。")
    if require_lcms:rule="研究对象和样本基质均有信息，且明确报告至少一种LC-MS分析平台才通过。未找到字段或未确认LC-MS则本次未通过。38项指标照常分析；不是质量评价。"
    return '<section class="panel"><div class="elig-head"><h2>初筛结果</h2><button type="button" class="detailbtn" data-elig-filter="">查看全部</button></div><div class="elig-chart">'+svg+'<div class="elig-legend-list">'+legend+'</div></div><details class="elig-rules"><summary>初筛标准及判定规则</summary><p>'+e(rule)+'</p></details><small>点击类别筛选下方数据集；图表始终统计本次全部数据集。</small></section>'


def render_compact(report,stem):
    ss=report["studies"]; fw=report["framework"];basic=str(report.get("version","")).startswith(("v1.5","v1.6"));require_lcms=str(report.get("version","")).startswith("v1.6")
    body='<style>.tabs{display:flex;gap:8px;border-bottom:1px solid #dce5e9;margin-top:20px}.tabs button{background:white;color:#506873;border-bottom:3px solid transparent;border-radius:7px 7px 0 0}.tabs button.active{color:#147c72;border-color:#147c72}.matrixbutton{background:none;padding:0}.matrixbutton:hover{outline:1px solid #147c72}.dim{background:#eaf2f3;font-weight:700}.titlecell{min-width:200px;max-width:280px}.titlecell .short{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}.detailbtn{padding:4px 8px;background:white;color:#147c72;border:1px solid #dce5e9;font-size:12px}.detail-facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}.fact{background:#f5f9fa;padding:12px;border-radius:8px}.fact b{display:block}.matrix td:not(:nth-child(-n+2)){text-align:center}.matrix th{white-space:nowrap}.indicator-detail{border-bottom:1px solid #e5edef;padding:8px 0}.summary{font-size:13px}.elig-head{display:flex;align-items:center;justify-content:space-between}.elig-head h2{margin:0}.elig-chart{display:flex;align-items:center;gap:26px;flex-wrap:wrap;margin:12px 0}.elig-chart svg{width:154px;height:154px;flex:0 0 154px}.elig-legend-list{flex:1;min-width:230px;max-width:500px;display:grid;gap:6px}.elig-legend{display:grid;grid-template-columns:14px 1fr auto 65px;align-items:center;gap:12px;text-align:left;background:#fff;color:#344e59;border:1px solid #dce5e9;border-radius:8px;padding:10px}.elig-legend:hover,.elig-legend[aria-pressed=true]{border-color:#147c72;background:#f0f8f6}.elig-dot{width:11px;height:11px;border-radius:3px}.elig-legend small{text-align:right}.elig-rules{margin:8px 0}.elig-rules p{font-size:13px}</style>'
    metrics=[("数据集",len(ss)),("符合初筛",sum(s["eligibility"]=="in_scope" for s in ss)),("数值表已核查",sum(s["resources"]["processed"]["status"]=="verified" for s in ss)),("原始文件访问已验证",sum(s["resources"]["raw_access"]["status"]=="verified" for s in ss))]
    body+='<section class="panel"><div class="grid">'+''.join(f'<div class="metric"><small>{e(k)}</small><strong>{v}</strong></div>' for k,v in metrics)+'</div><p class="muted">'+e("基础初筛：研究对象和样本基质有信息，检测平台必须明确为LC-MS。" if require_lcms else "基础初筛：研究对象、样本基质、检测平台均有信息即可通过（不限制类型）。" if basic else "初筛范围：人体 / 血液 / LC-MS。")+'38项指标仅统计信息存在性（1/0），不是质量评分；样本记录不是参与者人数。</p></section>'
    body+=eligibility_chart(ss,basic=basic,require_lcms=require_lcms)
    if ss and all(s.get("availability") for s in ss):
        body+='<section class="panel"><h2>38项信息找到情况</h2><p class="muted">只统计找到/未找到，不是质量得分。</p><table><thead><tr><th>数据集</th><th>1 / 0</th><th>找到比例</th></tr></thead><tbody>'
        for s in ss:
            a=s["availability"]
            body+=f'<tr><td>{link(s["study_url"],s["study_id"])}</td><td>{a["found"]} / {a["counts"]["0"]}</td><td><div style="height:10px;background:#e6ebed;border-radius:5px;overflow:hidden"><div style="width:{a["coverage"]}%;height:100%;background:#328575"></div></div><small>{a["coverage"]}%</small></td></tr>'
        body+='</tbody></table></section>'

    body+='<nav class="tabs"><button data-tab="overview" class="active">01 筛选总览</button><button data-tab="matrix">02 原始38项指标</button><button data-tab="detail">03 数据集详情</button></nav>'
    body+='<section class="panel tab" id="tab-overview"><h2>数据集清单</h2><div class="toolbar"><select id="scope-filter"><option value="">全部范围</option><option value="in_scope">符合初筛</option><option value="out_of_scope">范围之外</option><option value="review">待确认</option></select><select id="data-filter"><option value="">全部数值表</option><option value="verified">数值表已核查</option><option value="unknown">数值表未知</option></select><select id="ms2-filter"><option value="">全部MS2</option><option value="reported">MS2已报告</option><option value="unknown">MS2未确认</option></select><input id="screen-search" type="text" placeholder="搜索 ID / 名称 / 样本"><small id="screen-count"></small></div><div class="scroll"><table id="screen-table"><thead><tr><th>数据集 / 原始链接</th><th>样本 / 人数</th><th>平台 / 格式</th><th>定量类型</th><th>MS2描述</th><th>当前可处理</th><th>筛选状态</th></tr></thead><tbody>'
    for s in ss:
        sid=s["study_id"]; r=s["resources"]; eligibility=s["eligibility"]
        gates=s.get("gates",{})
        gate_names={"species":"研究对象","matrix":"样本基质","platform":"检测平台"} if basic else {"human":"人体","blood":"血液样本","lcms":"LC-MS"}
        gate_notes="；".join(gate_names.get(k,k)+("不符合" if v=="fail" else "待确认") for k,v in gates.items() if v!="pass")
        if basic:gate_notes=f'基础信息 {s["basic_found"]}/3'+(" · 未找到："+gate_notes.replace("不符合","") if gate_notes else "")
        if require_lcms:gate_notes=f'基础信息 {s["basic_found"]}/3；LC-MS：{s["lcms_gate"]["reason"]}'+("；缺失："+ "、".join(gate_names[k] for k in s.get("basic_missing",[])) if s.get("basic_missing") else "")
        ready="、".join({"研究画像/样本信息整理":"研究画像","样本分组与记录核查":"样本分组","测量表描述统计":"数值统计","混合QC精密度统计":"QC RSD"}.get(x,x) for x in s["ready"]) or "待核"
        quant="相对信号" if r["relative"]["status"]=="reported" else "绝对定量待核" if s["units"] else "未知"
        body+=f'<tr data-eligibility="{e(eligibility)}" data-processed="{e(r["processed"]["status"])}" data-ms2="{e(r["ms2"]["status"])}"><td class="titlecell"><b>{link(s["study_url"],sid+" ↗")}</b><div class="short">{e(s["title"])}</div><button class="detailbtn" data-target="{e(sid)}">查看详情</button></td><td>{e(r["matrix"].get("value") or "未知")}<br><small>记录 {e(s.get("sample_count") or "未知")}<br>人数 {e(r["participants"].get("value") or "未知")}</small></td><td>{e(" / ".join(s["analysis_type"]) or "未知")}<br><small>{e(r["raw_format"].get("value") or "原始格式未知")}</small></td><td>{e(quant)}<br><small>{e(" / ".join(s["units"]))}</small></td><td>{badge(STATE[r["ms2"]["status"]],"yes" if r["ms2"]["status"]=="reported" else "unknown")}</td><td>{e(ready)}<br><small>原始文件未验证</small></td><td>{badge(("通过" if eligibility=="in_scope" else "本次未通过") if basic else ELIG[eligibility],"yes" if eligibility=="in_scope" else "no" if eligibility=="out_of_scope" else "unknown")}{("<br><small>"+e(gate_notes)+"</small>") if gate_notes else ""}</td></tr>'
    body+='</tbody></table></div><p class="muted">数值统计只适用于已探测的分析项目。点击编号访问数据库，点击详情看证据。</p></section>'
    body+='<section class="panel tab" id="tab-matrix" hidden><h2>原始38项指标 · 信息存在性</h2><div class="toolbar"><select id="dimension-filter"><option value="">全部8个维度</option>'+''.join(f'<option value="{e(dim)}">{e(dim)}</option>' for dim in dict.fromkeys(p["dimension"] for p in fw))+'</select><small>1 = 找到对应信息；0 = 本次未找到（含不适用/未核实）。不是质量评分。</small></div><div class="scroll"><table class="matrix" id="indicator-matrix"><thead><tr><th>ID</th><th>原始指标</th>'+''.join('<th>'+link(s["study_url"],s["study_id"])+'</th>' for s in ss)+'</tr></thead><tbody>'
    maps=[{x["id"]:x for x in s["original_indicators"]} for s in ss];prev=None
    for p in fw:
        dim=p["dimension"]; ident=p["id"]
        if dim!=prev:
            body+=f'<tr class="dim" data-dimension="{e(dim)}"><td colspan="{len(ss)+2}">{e(ident[0]+" · "+dim)}</td></tr>';prev=dim
        body+=f'<tr data-dimension="{e(dim)}" data-original="{e(ident)}"><td>{e(ident)}</td><td>{e(p["question"])}</td>'
        for s,m in zip(ss,maps):
            item=m[ident]
            body+=f'<td><button class="matrixbutton" data-target="{e(s["study_id"])}" data-indicator="{e(ident)}">{badge(LABEL[item["state"]],"yes" if item["state"] in ("clue","1") else "unknown")}</button></td>'
        body+='</tr>'
    body+='</tbody></table></div><p class="muted">G维度仅统计后续比较基础信息，不评价可比性。点击单元格查看对应证据。</p></section>'
    body+='<section class="panel tab" id="tab-detail" hidden><h2>数据集详情</h2><div class="toolbar"><select id="detail-study">'+''.join(f'<option value="{e(s["study_id"])}">{e(s["study_id"]+" — "+s["title"])}</option>' for s in ss)+'</select></div>'
    for i,s in enumerate(ss):
        sid=s["study_id"];r=s["resources"]
        body+=f'<article data-detail="{e(sid)}" {"hidden" if i else ""}><h3>{e(s["title"])}</h3><p>{link(s["study_url"],"原始研究 / 下载入口 ↗")} · {link(s["summary_url"],"摘要")} · {link(s["analysis_url"],"分析方法")} · {link(s["factors_url"],"样本分组")}</p><div class="detail-facts">'
        for key in ("participants","matrix","instrument","raw_listing","raw_format","processed","mapping","raw_access","raw_ms2"):
            body+=f'<div class="fact"><small>{e(RESOURCE[key])}</small><b>{e(r[key].get("value") or STATE[r[key]["status"]])}</b></div>'
        body+='</div>'
        if basic:
            body+='<h3>基础信息存在性 · '+e(s["basic_found"])+'/3</h3><table><thead><tr><th>基础字段</th><th>1/0</th><th>识别结果</th><th>来源</th></tr></thead><tbody>'
            for k,v in s["basic_presence"].items():
                body+='<tr><td>'+e(v["label"])+'</td><td>'+badge(str(v["score"]),"yes" if v["score"] else "unknown")+'</td><td>'+e(" / ".join(v["values"]) or v["reason"])+'</td><td>'+" / ".join(link(x["url"],x["field"]) for x in v["evidence"])+'</td></tr>'
            if require_lcms:
                v=s["lcms_gate"];body+='<tr><td>LC-MS 准入要求</td><td>'+badge("通过" if v["status"]=="pass" else "未通过","yes" if v["status"]=="pass" else "unknown")+'</td><td>'+e(v["reason"])+'</td><td>'+" / ".join(link(x["url"],x["field"]) for x in v["evidence"])+'</td></tr>'
            body+='</tbody></table>'
        body+='<h3>当前处理能力</h3><table><tbody>'+''.join(f'<tr><td>{e(x["name"])}</td><td>{e({"ready":"当前可做","unknown":"待核实","blocked":"当前数据不适用"}[x["state"]])}</td><td>{e(x["reason"])}</td></tr>' for x in s["capabilities"])+'</tbody></table><h3>38项指标 · 证据</h3>'
        if s.get("availability"):
            a=s["availability"];body+=f'<p><b>找到 {a["found"]}/{a["total"]} 项 · {a["coverage"]}%</b>；未找到 {a["counts"]["0"]} 项。</p>'
        for x in s["original_indicators"]:
            body+=f'<details class="indicator-detail" data-indicator-detail="{e(x["id"])}"><summary>{e(x["id"]+" "+x["name"]+" · "+LABEL[x["state"]])}</summary><p class="muted">{e(x["reason"])}'+(" 后续需进一步评价。" if x["deferred"] and x["state"]=="clue" else "")+'</p>'
            if x.get("criterion"):body+=f'<p>检查：{e(x["criterion"])}</p>'
            for f in x["facts"]:body+=f'<p>{e(f["name"])} · {e(f["status"])} {e(f.get("value"))}</p>'
            for ev in x["evidence"]:body+='<p>'+link(ev.get("url"),"查看证据来源 ↗")+' <small>'+e(ev.get("field"))+'</small></p><blockquote>'+e(ev.get("quote"))+'</blockquote><small>'+e(ev.get("scope"))+'</small>'
            body+='</details>'
        if s.get("publication_audit"):
            a=s["publication_audit"];body+='<p>关联论文：'+link(a.get("url"),a.get("pmcid") or "来源")+' · '+e(a.get("status"))+'</p>'
        body+='<details><summary>其他资源与数据接口记录</summary>'
        for k,v in r.items():
            body+=f'<p>{e(RESOURCE.get(k,k))} · {e(STATE[v["status"]])} {e(v.get("value"))} <small>{e(v.get("reason"))}</small></p>'
            for ev in v.get("evidence",[])[:2]:body+='<p>'+link(ev.get("url"),"证据来源 ↗")+'</p>'
        for m in s["matrix_audit"]:body+='<p>'+link(m.get("url"),m.get("analysis_id") or "分析项目")+' · '+e(m.get("status"))+' · '+e(m.get("reason") or "")+'</p>'
        body+='</details></article>'
    body+='</section><section class="panel"><div class="toolbar"><a href="'+e(stem)+'.csv" download>筛选表 CSV</a><a href="'+e(stem)+'.xlsx" download>Excel</a><a href="'+e(stem)+'.json" download>JSON</a><button id="print-report" class="secondary">打印当前页</button></div><details><summary>指标依据及运行限制</summary><p>原始清单 Sheet2：38项编号指标。未编号备注：是否定量、是否有人群信息、需要能查找队列条件 跨队列整合指标待定。</p><p>只筛选输入的Study ID，不验证原始谱图或科学质量，不保存完整测量矩阵。</p></details></section>'
    if basic:body=body.replace("全部范围","全部基础筛选状态").replace("符合初筛","通过").replace("范围之外","本次未通过").replace('<option value="review">待确认</option>',"")
    script="""
const tabs=[...document.querySelectorAll('[data-tab]')],detail=document.getElementById('detail-study');
function showTab(n){for(const b of tabs)b.classList.toggle('active',b.dataset.tab===n);for(const x of document.querySelectorAll('.tab'))x.hidden=x.id!=='tab-'+n;}
function showStudy(){for(const x of document.querySelectorAll('[data-detail]'))x.hidden=x.dataset.detail!==detail.value;}
tabs.forEach(b=>b.onclick=()=>showTab(b.dataset.tab));detail.onchange=showStudy;
for(const b of document.querySelectorAll('[data-target]'))b.onclick=()=>{detail.value=b.dataset.target;showStudy();showTab('detail');const a=[...document.querySelectorAll('[data-detail]')].find(x=>x.dataset.detail===detail.value);for(const d of a.querySelectorAll('[data-indicator-detail]'))d.open=false;if(b.dataset.indicator){const d=[...a.querySelectorAll('[data-indicator-detail]')].find(x=>x.dataset.indicatorDetail===b.dataset.indicator);if(d){d.open=true;d.scrollIntoView({block:'center'});}}else document.getElementById('tab-detail').scrollIntoView({block:'start'});};
const eligButtons=[...document.querySelectorAll('[data-elig-filter]')];
for(const b of eligButtons)b.onclick=()=>{document.getElementById('scope-filter').value=b.dataset.eligFilter;document.getElementById('data-filter').value='';document.getElementById('ms2-filter').value='';document.getElementById('screen-search').value='';showTab('overview');filter();document.getElementById('tab-overview').scrollIntoView({block:'start'});};
function filter(){for(const b of eligButtons)b.setAttribute('aria-pressed',String(b.dataset.eligFilter===document.getElementById('scope-filter').value));let n=0;const a=document.getElementById('scope-filter').value,b=document.getElementById('data-filter').value,c=document.getElementById('ms2-filter').value,q=document.getElementById('screen-search').value.toLowerCase().trim();for(const r of document.querySelectorAll('#screen-table tbody tr')){const ok=(!a||r.dataset.eligibility===a)&&(!b||r.dataset.processed===b)&&(!c||r.dataset.ms2===c)&&r.textContent.toLowerCase().includes(q);r.hidden=!ok;if(ok)n++;}document.getElementById('screen-count').textContent='显示 '+n+' 个数据集';}
['scope-filter','data-filter','ms2-filter'].forEach(id=>document.getElementById(id).onchange=filter);document.getElementById('screen-search').oninput=filter;document.getElementById('dimension-filter').onchange=function(){for(const r of document.querySelectorAll('#indicator-matrix [data-dimension]'))r.hidden=!!this.value&&r.dataset.dimension!==this.value;};document.getElementById('print-report').onclick=()=>window.print();filter();showStudy();
"""
    return page("队列筛选报告",body,script,"<p>筛选总览 / 原始指标 / 数据集详情</p>")
