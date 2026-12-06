"""Standalone HTML and CSV report for the existing V1 online pipeline."""
import csv
import html
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

KINDS = {"documentation":"方法学证据", "fitness":"研究适用性", "quality":"质量验证"}
STATUS = {"yes":"满足", "no":"不满足", "unknown":"未知", "na":"不适用"}
CSS = """
:root{--ink:#173140;--muted:#667b86;--line:#dce5e9;--bg:#f3f7f8;--teal:#147c72;--red:#b74949;--grey:#b8c3c9}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 "Segoe UI","Microsoft YaHei",sans-serif}a{color:#08756c;text-decoration:underline;text-underline-offset:3px;overflow-wrap:anywhere}a:hover{color:#034d47}header{background:#173440;color:white;padding:24px 0}.wrap{max-width:1320px;margin:auto;padding:0 26px}.brand{font-size:12px;letter-spacing:2px;text-transform:uppercase;color:#9bd6cd;font-weight:700}h1{font-size:29px;line-height:1.25;margin:8px 0}h2{font-size:21px;margin:0 0 14px}h3{font-size:16px;margin:12px 0 8px}p{margin:8px 0}.muted,small{color:var(--muted)}header p{color:#d3e5e7}.panel{background:#fff;border:1px solid var(--line);border-radius:12px;padding:20px;margin:18px 0;box-shadow:0 2px 6px #17344008}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}.metric{padding:14px;background:#f5f9fa;border:1px solid var(--line);border-radius:9px}.metric strong{display:block;font-size:28px;font-variant-numeric:tabular-nums}.toolbar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:12px 0}button,.btn{border:0;border-radius:7px;background:#147c72;color:#fff;padding:10px 15px;font:inherit;font-weight:600;cursor:pointer;text-decoration:none;display:inline-block}button:disabled{opacity:.5;cursor:not-allowed}.secondary{background:white;border:1px solid var(--line);color:#173140}input,select{padding:10px 12px;border:1px solid #a9bec5;border-radius:7px;font:inherit;background:white;color:var(--ink)}input[type=text]{min-width:230px;flex:1}label{font-size:13px;font-weight:600}.scroll{overflow:auto;max-height:660px;border:1px solid var(--line);border-radius:7px}table{border-collapse:collapse;width:100%;font-size:13px}th,td{text-align:left;padding:10px 12px;vertical-align:top;border-bottom:1px solid #e5edef}th{position:sticky;top:0;background:#eaf2f3;z-index:1;color:#34525e}tr:nth-child(even){background:#fbfdfd}.status{display:inline-block;border-radius:5px;padding:3px 7px;font-size:12px;font-weight:700;white-space:nowrap}.yes{background:#e1f2ee;color:#14685e}.no{background:#f9e4e3;color:#983b3b}.unknown,.na{background:#e9edef;color:#52646d}.bar{display:flex;height:14px;border-radius:4px;overflow:hidden;background:#e9edef;min-width:100px}.seg-yes{background:var(--teal)}.seg-no{background:var(--red)}.seg-unknown{background:var(--grey)}.barrow{display:grid;grid-template-columns:minmax(140px,230px) 1fr minmax(110px,auto);gap:12px;align-items:center;margin:11px 0}.legend{display:flex;flex-wrap:wrap;gap:18px;font-size:13px;color:var(--muted)}.dot{display:inline-block;height:10px;width:10px;border-radius:2px;margin-right:5px}.note{padding:12px 14px;border-left:3px solid #91a8b0;background:#f0f5f6;font-size:13px}.study{scroll-margin-top:10px}.hidden,[hidden]{display:none!important}details{margin-top:7px}summary{cursor:pointer;color:#43646f;font-weight:600}blockquote{margin:8px 0;padding:8px 10px;background:#f1f6f7;border-left:2px solid #a1b7bd;white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px}.mono{font-family:Consolas,monospace;font-size:12px}.nowrap{white-space:nowrap}footer{padding:24px 0;color:var(--muted);font-size:12px}pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:300px;overflow:auto;background:#15343f;color:#d7e8eb;padding:15px;border-radius:8px;font:13px/1.5 Consolas,monospace}progress{width:100%;accent-color:var(--teal)}@media(max-width:700px){.wrap{padding:0 12px}.panel{padding:13px}.barrow{grid-template-columns:1fr}.toolbar{align-items:stretch}h1{font-size:23px}}@media print{header{background:white;color:#173140}.toolbar,.no-print{display:none}.scroll{max-height:none;overflow:visible}.panel{break-inside:avoid}}
"""


def e(value):
    return html.escape("" if value is None else str(value), quote=True)


def link(url, label="原始来源 ↗"):
    try:
        u = urlsplit(str(url))
        if u.scheme not in ("https","http") or not u.netloc or u.username or u.password:
            return e(label)
    except ValueError:
        return e(label)
    return f'<a href="{e(url)}" target="_blank" rel="noopener noreferrer">{e(label)}</a>'


def page(title, content, script="", extra_header=""):
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{e(title)}</title>
<style>{CSS}</style></head><body><header><div class="wrap"><div class="brand">COHORT AUTORESEARCH / ONLINE EVALUATION</div><h1>{e(title)}</h1>{extra_header}</div></header>
<main class="wrap">{content}</main><footer class="wrap">AutoResearch · 本地运行 · 研究原型，非经验证的科学质量总分</footer><script>{script}</script></body></html>"""


def pct(value):
    return "—" if value is None else f"{float(value):.1f}%"


def bar(yes,no,unknown):
    n=yes+no+unknown
    parts=[("yes",yes),("no",no),("unknown",unknown)]
    return '<div class="bar" role="img" aria-label="'+e(f"满足 {yes}，不满足 {no}，未知 {unknown}")+'">'+''.join(
        f'<span class="seg-{k}" style="width:{100*v/n if n else 0:.3f}%"></span>' for k,v in parts)+'</div>'


def table(headers, rows):
    return '<div class="scroll"><table><thead><tr>'+''.join(f'<th>{e(h)}</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{c}</td>' for c in r)+'</tr>' for r in rows)+'</tbody></table></div>'


def csvsafe(v):
    if v is None: return ""
    if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@","\t","\r")):
        return "'"+v
    return v


def write_csv(report,path):
    columns=["study_id","parent","dimension","atomic_id","kind","criterion","status","score","reason","evidence_urls","evidence_json","candidate_json"]
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f);w.writerow(columns)
        for s in report["studies"]:
            dims={p["id"]:p["dimension"] for p in s["parents"]}
            for r in s["checks"]:
                ev=r.get("evidence",[])
                w.writerow([csvsafe(v) for v in [s["study_id"],r["parent"],dims.get(r["parent"]),r["id"],r["kind"],r["criterion"],r["status"],r["score"],r["reason"]," | ".join(dict.fromkeys(str(x.get("url","")) for x in ev)),json.dumps(ev,ensure_ascii=False),json.dumps(r.get("model_candidates",[]),ensure_ascii=False)]])


def evidence_html(records, candidate=False):
    if not records: return '<span class="muted">未找到可核实证据</span>'
    bits=[]
    for x in records:
        desc=e(x.get("field") or "来源")+(" · "+e(x.get("scope")) if x.get("scope") else "")
        if candidate:desc+=" · "+e(x.get("status") or "待复核")
        bits.append(f'<div>{link(x.get("url"),"查看来源 ↗")} <small>{desc}</small>'
                    + (f'<div>{e(x.get("value"))}</div>' if candidate and x.get("value") else "")
                    +f'<blockquote>{e(x.get("quote"))}</blockquote></div>')
    return f'<details><summary>{len(records)} 条{"候选" if candidate else "原始"}证据 · 展开</summary>'+''.join(bits)+'</details>'


def render_report(report,stem,available=()):
    if not re.fullmatch(r"[A-Za-z0-9_-]+",stem):raise ValueError("Unsafe report name")
    studies=report["studies"]
    downloads=''.join(f'<a class="btn secondary" href="{e(stem+ext)}" download>{label}</a>' for ext,label in [(".json","JSON"),(".csv","CSV"),(".xlsx","Excel")] if ext in available)
    content=f'<section class="panel"><h2>本次运行</h2><div class="grid"><div class="metric"><small>研究数</small><strong>{len(studies)}</strong></div><div class="metric"><small>原子条件 / 每项研究</small><strong>{e(report.get("atomic_rule_count"))}</strong></div><div class="metric"><small>总耗时 / 秒</small><strong>{e(report.get("elapsed_seconds"))}</strong></div><div class="metric"><small>推理模型</small><strong style="font-size:21px">{e(report.get("model"))}</strong></div></div><p class="muted">{e(report.get("created_at"))} · {e(report.get("version"))}</p><div class="toolbar">{downloads}<button class="secondary" id="print-report">打印 / 保存 PDF</button></div><div class="note">满足 = 1，不满足 = 0，未知 = 未评价。三类评分分别展示；未知不是失败，方法证据覆盖率不是实际科学质量总分。</div></section>'
    legend='<div class="legend"><span><i class="dot seg-yes"></i>满足</span><span><i class="dot seg-no"></i>不满足</span><span><i class="dot seg-unknown"></i>未知</span></div>'
    rows=[]
    for s in studies:
        for k,d in s["scores"].items():
            rows.append([e(s["study_id"]),e(KINDS.get(k,k)),e(d["yes"]),e(d["no"]),e(d["unknown"]),pct(d["coverage_percent"]),("?" if k=="documentation" else pct(d["known_only_percent"])),pct(d["lower_bound_percent"])+" – "+pct(d["upper_bound_percent"])])
    content+='<section class="panel"><h2>研究间对比</h2>'+legend+table(["Study ID","评价类型","满足","不满足","未知","覆盖率","已知项得分","可能区间"],rows)+'</section>'
    opts=''.join(f'<option value="{e(s["study_id"])}">{e(s["study_id"])} — {e(s.get("title"))}</option>' for s in studies)
    content+=f'<section class="panel no-print"><h2>逐研究查看</h2><div class="toolbar"><label for="study-select">研究</label><select id="study-select">{opts}</select><label for="status-filter">状态</label><select id="status-filter"><option value="">全部</option><option value="yes">满足</option><option value="no">不满足</option><option value="unknown">未知</option><option value="na">不适用</option></select><label for="kind-filter">类型</label><select id="kind-filter"><option value="">全部</option>'+''.join(f'<option value="{k}">{v}</option>' for k,v in KINDS.items())+'</select><input id="search" type="text" placeholder="搜索 ID、指标、证据…"></div><small id="result-count" aria-live="polite"></small></section>'
    for idx,s in enumerate(studies):
        sid=s["study_id"]
        dims={p["id"]:p["dimension"] for p in s["parents"]}
        names={p["id"]:p["name"] for p in s["parents"]}
        totals={};groups={}
        for p in s["parents"]:
            a=groups.setdefault(p["dimension"],[0,0,0])
            for i,k in enumerate(["yes","no","unknown"]):a[i]+=p[k]
        gates=' · '.join(f'{e(k)}: {e(v)}' for k,v in s["gates"].items())
        f=s.get("factor_audit",{});c=f.get("counts",{})
        studyurl="https://www.metabolomicsworkbench.org/data/DRCCMetadata.php?Mode=Study&StudyID="+sid
        content+=f'<article class="study" data-study="{e(sid)}" {"hidden" if idx else ""}><section class="panel"><div class="brand" style="color:#147c72">{e(sid)}</div><h2>{e(s.get("title") or sid)}</h2><p>{link(studyurl,"Workbench 研究主页 ↗")} · {link("https://www.metabolomicsworkbench.org/rest/study/study_id/"+sid+"/summary","REST 摘要 ↗")}</p><p class="muted">准入条件：{gates}</p><div class="grid"><div class="metric"><small>数据库样本记录（非人数）</small><strong>{e(s.get("repository_sample_count") or "—")}</strong></div><div class="metric"><small>实际运行时间 / 秒</small><strong>{e(s.get("seconds"))}</strong></div><div class="metric"><small>质量验证已确认</small><strong>{s["scores"]["quality"]["yes"]}/{s["scores"]["quality"]["total"]}</strong></div></div><h3>八维度评价分布</h3>{legend}'
        for dim,(y,n,u) in groups.items():
            content+=f'<div class="barrow"><span>{e(dim)}</span>{bar(y,n,u)}<small>{y} 满足 / {n} 不满足 / {u} 未知</small></div>'
        content+='<p class="muted"><small>维度图统计原子条件的证据状态，不代表各维度实际质量分。</small></p></section>'
        content+='<section class="panel"><h2>38 项原始指标</h2>'+table(["ID","评价维度","指标","原子条件","满足","不满足","未知"],[[e(p["id"]),e(p["dimension"]),e(p["name"]),e(p["atomic_checks"]),e(p["yes"]),e(p["no"]),e(p["unknown"])] for p in s["parents"]])+'</section>'
        content+='<section class="panel"><h2>原子评价条件与证据</h2><p class="muted">每条原文证据可展开，并直接跳转至原始来源。未知项不赋予 0 分。</p><div class="scroll"><table class="atomic"><thead><tr><th>ID / 原始指标</th><th>原子条件</th><th>类型</th><th>状态 / 分值</th><th>判断理由及原始证据</th></tr></thead><tbody>'
        for r in s["checks"]:
            st=r["status"]; safe_status=st if st in STATUS else "unknown"
            score="—" if r["score"] is None else e(r["score"])
            content+=f'<tr data-status="{e(st)}" data-kind="{e(r["kind"])}"><td class="nowrap"><b>{e(r["id"])}</b><br><small>{e(names.get(r["parent"]))}</small></td><td>{e(r["criterion"])}</td><td>{e(KINDS.get(r["kind"],r["kind"]))}</td><td><span class="status {safe_status}">{e(STATUS.get(st,st))}</span><br>{score}</td><td>{e(r["reason"])}{evidence_html(r.get("evidence",[]))}'
            if r.get("model_candidates"):content+=evidence_html(r["model_candidates"],True)
            content+='</td></tr>'
        content+='</tbody></table></div></section>'
        content+=f'<section class="panel"><h2>在线样本映射核查</h2><p>{link(f.get("url"),"查看 factors API ↗")} · {e(f.get("status"))} · {e(f.get("mapping_status"))}</p>'+table(["统计项目","计数"],[[e(k),e(v)] for k,v in c.items()])+'<p class="note">此处是元数据字段完整性核查，不是原始文件实际访问或谱图内容验证。混合QC标签计数为0不代表不存在QC。</p></section>'
        matrix=s.get("matrix_audit",[])
        if matrix:
            content+='<section class="panel"><h2>??????????????</h2><p class="note">???????????????????????????QC RSD?????????????????</p>'
            content+=table(["Analysis ID","??","???","???","???","???","??QC?","QC RSD???","QC RSD???","??/??"],[[e(m.get("analysis_id")),e(m.get("status")),e(m.get("rows")),e(m.get("features")),pct(m.get("missing_percent")),pct(m.get("zero_percent")),e(m.get("matched_pooled_qc_rows")),e(m.get("qc_rsd_feature_count")),pct(m.get("qc_median_rsd_percent")),link(m.get("url"),"??? ?")+"<br>"+e(m.get("scope") or m.get("reason"))] for m in matrix])
            content+='</section>'
        follow=s.get("follow_up",{})
        candidate_count=sum(len(r.get("model_candidates",[])) for r in s["checks"])
        content+=f'<section class="panel"><h2>补充研究与获取日志</h2><p>补充文献：{e(follow.get("status"))} {e(follow.get("error"))} · {link(follow.get("url"),"查看检索 ↗")} · Qwen 调用 {len(s.get("llm_log",[]))} 次 · 候选证据 {candidate_count} 条</p>'
        content+=table(["数据源","状态","耗时（秒）","响应大小"],[[link(x.get("url"),x.get("url","来源")),e(x.get("status")),e(x.get("seconds")),e(x.get("bytes"))] for x in s.get("fetch_log",[])])
        content+='</section></article>'
    content+='<section class="panel"><h2>研究限制</h2><ul>'+''.join(f'<li>{e(x)}</li>' for x in report.get("limitations",[]))+'</ul></section>'
    script="""
const sel=document.getElementById('study-select'), statusFilter=document.getElementById('status-filter'), kindFilter=document.getElementById('kind-filter'), search=document.getElementById('search');
function apply(){let shown=0,total=0;for(const study of document.querySelectorAll('.study')){const active=study.dataset.study===sel.value;study.hidden=!active;if(!active)continue;for(const row of study.querySelectorAll('.atomic tbody tr')){total++;const show=(!statusFilter.value||row.dataset.status===statusFilter.value)&&(!kindFilter.value||row.dataset.kind===kindFilter.value)&&row.textContent.toLowerCase().includes(search.value.toLowerCase().trim());row.hidden=!show;if(show)shown++;}}document.getElementById('result-count').textContent='显示 '+shown+' / '+total+' 条原子评价记录';}
[sel,statusFilter,kindFilter].forEach(x=>x.addEventListener('change',apply));search.addEventListener('input',apply);document.getElementById('print-report').addEventListener('click',()=>window.print());apply();
"""
    return page("在线队列评价报告",content,script,"<p>原始证据、指标评价、数据核查及运行记录</p>")


def generate(path):
    path=Path(path)
    report=json.loads(path.read_text(encoding="utf-8-sig"))
    if not str(report.get("version","")).startswith(("v1.0","v1.1")) or not report.get("studies"):
        raise ValueError("Not a V1 report")
    write_csv(report,path.with_suffix(".csv"))
    available=[ext for ext in (".json",".csv",".xlsx") if path.with_suffix(ext).is_file()]
    out=path.with_suffix(".html")
    out.write_text(render_report(report,path.stem,available),encoding="utf-8")
    return out


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("report",type=Path)
    a=p.parse_args();print(generate(a.report))
