"""Progressive-disclosure V2.2 report. Data inventory first, evidence on demand."""
from collections import Counter
from dashboard_report import e,link,page
from v2_discovery import SOURCES
from v2_dimensions import dimension_summary
from screening_view import RESOURCE as RESOURCE_NAMES
from v2_report import CSS, GATES, REPOS, LEVEL, ELIG, tag,state,gate, qtype, dims,dim_bar,detail_evidence
EXTRA="""<style>
[hidden]{display:none!important}.pagehead{display:flex;align-items:center;justify-content:space-between;gap:12px}.pagehead h2{margin:0}.summaryline{display:flex;align-items:center;gap:22px;flex-wrap:wrap;padding:10px 0}.donut{width:122px;height:122px;flex:none}.outcomes{display:flex;gap:8px;flex-wrap:wrap;flex:1}.outcome{flex:1;min-width:92px;border:1px solid #dbe4e7;border-radius:8px;background:white;color:#314952;padding:10px 12px;text-align:left}.outcome strong{display:block;font-size:25px;line-height:1.2}.outcome[aria-pressed=true]{border-color:#176c64;background:#eef8f5}.outcome small{display:block;color:#607780}.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px}.subtle{font-size:12px;color:#627780}.reportnav{position:sticky;top:0;z-index:3;background:white}.reportnav button{padding:10px 14px}.studytitle{min-width:200px;max-width:330px}.studytitle .truncate{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}.secondary-link{background:white;color:#176c64;border:1px solid #dce5e9;padding:5px 10px;font-size:12px}.matrixview{max-height:520px}.matrixview table{min-width:650px}.matrixview th:first-child,.matrixview td:first-child{position:sticky;left:0;background:white;z-index:1}.matrixview th:first-child{z-index:2}.matrixview th{background:#f4f8f9}.dimnav{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}.dimnav button{border:1px solid #dce5e9;color:#34525e;background:white;padding:7px 10px}.dimnav button.active{background:#dceeea;border-color:#176c64;color:#176c64}.dimnav small{display:block;font-size:11px}.factline{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}.factline .fact{min-width:0;overflow-wrap:anywhere}.indrow{display:flex;align-items:center;gap:12px}.indrow .status{margin-left:auto}.detail-title{margin:10px 0}.decisionnote{padding:8px 0;color:#627780;font-size:13px}.compact table td{vertical-align:top}.audit{margin-top:14px;border-top:1px solid #e3e9ec;padding-top:8px}.summarybar{margin:4px 0}.summarybar small{font-size:11px}.compact .meter{height:7px}.source-row{grid-template-columns:minmax(120px,1fr) 1fr 36px}.scroll{max-height:580px}.compact details summary{cursor:pointer}.compact blockquote{max-height:180px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}.reportfooter{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}.reportfooter a{margin-right:12px}.compact .status{white-space:nowrap}.hero-title{font-size:16px}@media(max-width:800px){.factline{grid-template-columns:repeat(2,minmax(0,1fr))}.reportnav button{padding:8px;font-size:13px}.outcome{min-width:75px}.summaryline{gap:10px}.donut{width:100px;height:100px}.studytitle{min-width:175px}}@media print{.reportnav{position:static}}
</style>"""
def report_view(r,stem):
    ss=r["studies"];fw=r["framework"];required=r["required"];logs=r["sources"];n=len(ss)
    counts=Counter(s["eligibility"] for s in ss)
    groups=[("in_scope","通过","#328575"),("out_of_scope","未通过","#B74949"),("review","待确认","#A8B1BA")]
    pct=lambda v:100*v/n if n else 0
    arcs=[];offset=0
    for k,label,col in groups:
        v=pct(counts[k])
        if v:arcs.append(f'<circle cx="60" cy="60" r="45" fill="none" stroke="{col}" stroke-width="14" pathLength="100" stroke-dasharray="{v:.8f} {100-v:.8f}" stroke-dashoffset="{-offset:.8f}" transform="rotate(-90 60 60)"/>')
        offset+=v
    chart='<svg class="donut" viewBox="0 0 120 120" role="img" aria-label="初筛分布"><circle cx="60" cy="60" r="45" fill="none" stroke="#eef2f3" stroke-width="14"/>'+''.join(arcs)+f'<text x="60" y="59" text-anchor="middle" font-size="25" font-weight="700" fill="#263b44">{n}</text><text x="60" y="77" text-anchor="middle" font-size="10" fill="#607780">候选记录</text></svg>'
    body=CSS+EXTRA+'<div class="compact"><section class="panel"><div class="pagehead"><h2>筛选结果</h2><a href="/" class="secondary-link">返回运行工作台</a></div><p><b>'+e(r["query"])+'</b> <span class="subtle">｜'+e(" · ".join(GATES[k] for k in required))+'</span></p><div class="summaryline">'+chart+'<div class="outcomes">'
    for k,label,col in groups:body+=f'<button class="outcome" data-elig-filter="{k}" aria-pressed="false"><small><span class="dot" style="background:{col}"></span>{label}</small><strong>{counts[k]}</strong><small>{pct(counts[k]):.1f}%</small></button>'
    body+='</div></div><div class="reportfooter"><span class="subtle">来源 '+str(sum(x["status"]=="ok" for x in logs))+'/'+str(len(logs))+' 已响应 · '+str(sum(s["verification_level"]=="primary_metadata" for s in ss))+' 条原库核查 · '+str(sum(s["resources"]["processed"]["status"]=="verified" for s in ss))+' 条数值表已核查</span><button class="secondary-link" data-elig-filter="">查看全部</button></div></section>'
    body+='<nav class="nav reportnav"><button data-tab="overview" class="active">01 数据集</button><button data-tab="matrix">02 八维度评价</button><button data-tab="detail">03 详细报告</button></nav>'
    body+='<section class="panel tab" id="tab-overview"><div class="toolbar"><input id="screen-search" placeholder="搜索编号 / 研究名称"><select id="scope-filter"><option value="">全部状态</option><option value="in_scope">通过</option><option value="out_of_scope">未通过</option><option value="review">待确认</option></select><select id="repo-filter"><option value="">全部仓储</option>'+''.join(f'<option value="{e(k)}">{e(REPOS.get(k,k))}</option>' for k in sorted({s["repository"] for s in ss}))+'</select><small id="screen-count"></small></div><details><summary>更多筛选条件</summary><div class="toolbar"><select id="data-filter"><option value="">全部数值表</option><option value="verified">数值表已核查</option><option value="unknown">数值表未知</option></select><select id="ms2-filter"><option value="">全部MS2</option><option value="pass">有采集描述</option><option value="unknown">未确认</option><option value="fail">未通过</option></select></div></details><div class="scroll"><table id="screen-table"><thead><tr><th>数据集</th><th>样本 / 平台</th><th>资源与处理能力</th><th>初筛</th></tr></thead><tbody>'
    for j,s in enumerate(ss):
        rr=s["resources"];el=s["eligibility"];repo=REPOS.get(s["repository"],s["repository"])
        reasons="、".join(GATES[k]+("不符" if s["gates"][k]=="fail" else "待核") for k in required if s["gates"][k]!="pass")
        platform=" / ".join(s.get("analysis_type",[])) or "平台未知"
        matrix=rr["matrix"].get("value") or "基质未知"
        readiness="数值统计已验证" if rr["processed"]["status"]=="verified" else "研究元数据已读取" if s["verification_level"]=="primary_metadata" else "候选记录"
        a=s.get("availability",{});presence_note=f' · 信息 {a["found"]}/{a["total"]}' if "found" in a else ""
        body+=f'<tr data-eligibility="{e(el)}" data-repo="{e(s["repository"])}" data-processed="{e(rr["processed"]["status"])}" data-ms2="{e(s["gates"]["ms2"])}"><td class="studytitle"><b>{link(s["study_url"],s["study_id"])}</b> <small>{e(repo)}</small><div class="truncate">{e(s["title"])}</div><button class="secondary-link" data-target="{j}">详情</button></td><td>{e(matrix)}<br><small>{e(platform)} · 记录 {e(s.get("sample_count") or "未知")}</small></td><td><b>{e(readiness)}</b><br><small>{e(presence_note)}</small><br><small>{e(qtype(s))} · MS2 {e({"pass":"有描述","fail":"未通过","unknown":"待核"}[s["gates"]["ms2"]])}'+(' · 受控目录' if s.get("access_type")=="controlled_catalog" else '')+f'</small></td><td>{tag(ELIG[el],"yes" if el=="in_scope" else "no" if el=="out_of_scope" else "unknown")}<br><small>{e(reasons)}</small></td></tr>'
    body+='</tbody></table></div><p class="subtle">初筛仅判断本次必要条件；通过不等于质量达标。样本记录不等于参与者人数。</p><details class="audit"><summary>来源覆盖、检索限制与运行记录</summary><p>每来源最多 '+e(r["limit_per_source"])+' 条候选，按编号去重，不代表穷尽搜索。</p>'
    mx=max([x.get("selected",0) for x in logs]+[1])
    for x in logs:
        body+=f'<div class="source-row"><span>{e(SOURCES[x["source"]][0])}<br><small>{e(x["status"])}</small></span><div class="source-track"><span style="width:{100*x.get("selected",0)/mx:.1f}%"></span></div><b>{x.get("selected",0)}</b></div><small>{link(x.get("url"),"检索接口")} · 返回 {e(x.get("reported_hits","未知"))} · {e(x.get("reason",""))}</small>'
    body+='<p>耗时 '+e(r["elapsed_seconds"])+' 秒。</p>'+''.join('<p class="subtle">'+e(x)+'</p>' for x in r["limitations"])+'</details></section>'
    body+='<section class="panel tab" id="tab-matrix" hidden><h2>分维度对比</h2><p class="subtle">一次查看一个维度；1 = 找到对应信息；0 = 本次未找到（含未确认/不适用），不是质量分。</p><div class="dimnav" id="compare-dims">'
    groups2=list(dict.fromkeys(f["id"][0] for f in fw))
    names={f["id"][0]:f["dimension"] for f in fw}
    for k in groups2:body+=f'<button data-compare="{k}" class="{"active" if k==groups2[0] else ""}" title="{e(names[k])}">{e(k)}<small>{e(names[k])}</small></button>'
    body+='</div>'
    maps=[{x["id"]:x for x in s["original_indicators"]} for s in ss]
    for k in groups2:
        body+=f'<div data-dim-pane="{k}" {"hidden" if k!=groups2[0] else ""}><h3>{e(names[k])}</h3><div class="scroll matrixview"><table class="matrix"><thead><tr><th>原始指标</th>'+''.join('<th>'+link(s["study_url"],s["study_id"])+'</th>' for s in ss)+'</tr></thead><tbody>'
        body+='<tr><td><b>找到 / 总项数</b></td>'
        for j,s in enumerate(ss):
            d=next(x for x in dims(s) if x["id"]==k);label=f'{d["known"]}/{d["applicable"]}' if d.get("assessment")=="presence" or k!="G" else "待定"
            body+=f'<td><button class="dimcell" data-dim-target="{j}" data-dim="{k}">{e(label)}{dim_bar(d)}</button></td>'
        body+='</tr>'
        for f in fw:
            if not f["id"].startswith(k):continue
            i=f["id"];body+=f'<tr data-original="{e(i)}"><td>{e(i+" "+f["question"])}</td>'
            for j,m in enumerate(maps):body+=f'<td><button class="cell" data-target="{j}" data-indicator="{i}">{state(m[i]["status"])}</button></td>'
            body+='</tr>'
        body+='</tbody></table></div></div>'
    body+='<p class="subtle">1 找到 · 0 本次未找到；G只检查比较基础信息，不评价可比性。点击指标查看证据。</p></section>'
    body+='<section class="panel tab" id="tab-detail" hidden><h2>数据集详细报告</h2><select id="detail-study">'+''.join(f'<option value="{j}">{e(s["study_id"]+" — "+s["title"])}</option>' for j,s in enumerate(ss))+'</select>'
    for j,s in enumerate(ss):
        rr=s["resources"]
        body+=f'<article data-detail="{j}" {"hidden" if j else ""}><h3 class="detail-title">{e(s["title"])}</h3><p>{link(s["study_url"],"原始数据集 ↗")} · {e(LEVEL[s["verification_level"]])}</p><div class="factline">'
        for label,v in [("样本基质",rr["matrix"].get("value")),("研究人数（报告值）",rr["participants"].get("value")),("样本记录",s.get("sample_count")),("仪器",rr["instrument"].get("value")),("测量单位",qtype(s)),("原始文件访问",rr["raw_access"]["status"])]:
            body+=f'<div class="fact"><small>{e(label)}</small><b>{e(v or "未知")}</b></div>'
        body+='</div><p class="decisionnote">'+ ' · '.join(GATES[k]+": "+gate(s["gates"][k]) for k in required)+'</p><details><summary>可执行处理及数据资源</summary>'
        for x in s["capabilities"]:body+='<p><b>'+e(x["name"])+'</b> · '+e(x["state"])+' · '+e(x["reason"])+'</p>'
        for k,v in rr.items():
            body+=f'<details><summary>{e(RESOURCE_NAMES.get(k,k))} · {e(v["status"])} {e(v.get("value") or "")}</summary><p>{e(v.get("reason"))}</p>{detail_evidence(v.get("evidence",[]))}</details>'
        body+='</details><h3>原始指标 · 选择维度</h3>'
        if "found" in s.get("availability",{}):
            a=s["availability"];body+=f'<p>找到 {a["found"]}/{a["total"]} 项 · {a["coverage"]}%；未找到 {a["counts"]["0"]} 项。</p>'
        body+='<div class="dimnav">'
        for d in dims(s):
            k=d["id"];label=f'{d["known"]}/{d["applicable"]}' if d.get("assessment")=="presence" or k!="G" else "待定"
            body+=f'<button data-local-dim="{k}" class="{"active" if k=="A" else ""}">{e(k+" "+d["short"])}<small>{e(label)}</small>{dim_bar(d)}</button>'
        body+='</div>'
        for d in dims(s):
            k=d["id"];body+=f'<div data-local-pane="{k}" {"hidden" if k!="A" else ""}><p class="subtle">{e(d["limit"])}</p>'
            for x in s["original_indicators"]:
                if not x["id"].startswith(k):continue
                body+=f'<details class="indicator" data-indicator-detail="{e(x["id"])}"><summary><span>{e(x["id"]+" "+x["name"])}</span> · {state(x["status"])}</summary><p><b>判据：</b>{e(x["criterion"])}</p><p>{e(x["reason"])}</p><p class="subtle">{e(x.get("evidence_level",""))} · {e(x.get("scientific_limit",""))}</p>{detail_evidence(x["evidence"])}</details>'
            body+='</div>'
        body+='<details class="audit"><summary>关联数据集、论文和核查记录</summary>'
        for x in s.get("linked_datasets",[]):body+='<p>'+link(x["url"],x["id"])+' · '+e(x["evidence"])+'</p>'
        for x in s.get("linked_articles",[]):body+='<p>'+link(x["url"],x.get("title") or x["doi"])+' · '+e(x["scope"])+'</p>'
        body+='<p class="subtle">匹配词：'+e(" / ".join(s["discovery"].get("matched_terms",[])) or "未确认")+' · '+e(s.get("query_match","unknown"))+'</p>'
        if s.get("file_inventory"):body+='<p>已列出文件格式（未下载）：'+e(s["file_inventory"])+'</p>'
        if s["discovery"].get("description"):body+='<details><summary>检索记录描述</summary><p>'+e(s["discovery"]["description"])+'</p></details>'
        for doi in s["discovery"].get("related_versions",[]):body+='<p>'+link("https://doi.org/"+doi,doi)+' · 关联版本，未合并</p>'
        for u in s["discovery"].get("source_urls",[]):body+='<p>'+link(u,"检索来源")+'</p>'
        for m in s["matrix_audit"]:
            body+='<p>'+link(m.get("url"),m.get("analysis_id") or "分析项目")+' · '+e(m.get("status"))+' · '+e(m.get("reason") or "")+'</p>'
            if m.get("status")=="computed":body+=f'<p class="subtle">{e(m.get("rows"))}×{e(m.get("features"))} · 显式缺失率 {e(m.get("missing_percent"))}% · 零值比例 {e(m.get("zero_percent"))}% · QC RSD {e(m.get("qc_median_rsd_percent") if m.get("qc_median_rsd_percent") is not None else "未知")} · {e(m.get("scope"))}</p>'
        for x in s["fetch_log"]:body+='<p>'+link(x.get("url"),"核查接口")+' · '+e(x.get("status"))+' '+e(x.get("reason") or x.get("scope"))+'</p>'
        body+='</details></article>'
    body+='</section><section class="panel reportfooter"><span class="subtle">AutoResearch · 信息存在性筛选，不生成质量分</span><div>'+''.join(f'<a href="{e(stem+ext)}" download>{name}</a>' for ext,name in [(".xlsx","Excel"),(".csv","CSV"),(".json","JSON")])+'<button id="print-report" class="secondary-link">打印</button></div></section></div>'
    js="""
const q=s=>document.querySelector(s), all=s=>[...document.querySelectorAll(s)], detail=q('#detail-study');
function showTab(n){all('[data-tab]').forEach(b=>b.classList.toggle('active',b.dataset.tab===n));all('.tab').forEach(x=>x.hidden=x.id!=='tab-'+n)}
function showStudy(){all('[data-detail]').forEach(x=>x.hidden=x.dataset.detail!==detail.value)}
function local(a,k){for(const b of a.querySelectorAll('[data-local-dim]'))b.classList.toggle('active',b.dataset.localDim===k);for(const p of a.querySelectorAll('[data-local-pane]'))p.hidden=p.dataset.localPane!==k}
function select(j,k,i){detail.value=j;showStudy();showTab('detail');let a=all('[data-detail]').find(x=>x.dataset.detail===detail.value);if(!a)return;local(a,k||'A');for(const x of a.querySelectorAll('[data-indicator-detail]'))x.open=!!i&&x.dataset.indicatorDetail===i}
all('[data-tab]').forEach(b=>b.onclick=()=>showTab(b.dataset.tab));detail.onchange=showStudy;
all('[data-target]').forEach(b=>b.onclick=()=>select(b.dataset.target,b.dataset.indicator?.[0],b.dataset.indicator));
all('[data-dim-target]').forEach(b=>b.onclick=()=>select(b.dataset.dimTarget,b.dataset.dim,null));
all('[data-local-dim]').forEach(b=>b.onclick=()=>local(b.closest('article'),b.dataset.localDim));
all('[data-compare]').forEach(b=>b.onclick=()=>{all('[data-compare]').forEach(x=>x.classList.toggle('active',x===b));all('[data-dim-pane]').forEach(x=>x.hidden=x.dataset.dimPane!==b.dataset.compare)});
function filter(){const v=id=>q('#'+id).value,a=v('scope-filter'),b=v('repo-filter'),c=v('data-filter'),d=v('ms2-filter'),t=v('screen-search').toLowerCase().trim();let n=0;all('#screen-table tbody tr').forEach(r=>{r.hidden=!((!a||r.dataset.eligibility===a)&&(!b||r.dataset.repo===b)&&(!c||r.dataset.processed===c)&&(!d||r.dataset.ms2===d)&&r.textContent.toLowerCase().includes(t));if(!r.hidden)n++});q('#screen-count').textContent='显示 '+n+' 个数据集';all('[data-elig-filter]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.eligFilter===a)))}
['scope-filter','repo-filter','data-filter','ms2-filter'].forEach(id=>q('#'+id).onchange=filter);q('#screen-search').oninput=filter;
all('[data-elig-filter]').forEach(b=>b.onclick=()=>{q('#scope-filter').value=b.dataset.eligFilter;['repo-filter','data-filter','ms2-filter','screen-search'].forEach(id=>q('#'+id).value='');showTab('overview');filter()});
q('#print-report').onclick=()=>window.print();filter();showStudy();
"""
    return page("AutoResearch "+e(r["version"]),body,js,"<p>跨库发现与资源筛选</p>")
