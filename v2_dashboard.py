"""Local V2 discovery dashboard; V1 server remains unchanged."""
import argparse,json,os,re,secrets,subprocess,sys,threading,uuid,webbrowser
from datetime import datetime
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
from dashboard_report import e,page
from v2_discovery import SOURCES,query_terms,canonical
from v2_report import GATES
ROOT=Path(__file__).resolve().parent;OUTPUT=ROOT/"outputs"
TOKEN=secrets.token_urlsafe(24);LOCK=threading.Lock()
JOB={"state":"idle","stage":"idle","sources":[],"studies":[],"log":[],"total":0,"completed":0,"report":None}

def validate(d):
    if not isinstance(d,dict):raise ValueError("Invalid input")
    query=d.get("query","").strip()
    if not 1<=len(query)<=300 or not query_terms(query):raise ValueError("请输入有效研究关键词，支持常见中英文关键词")
    sources=d.get("sources",[])
    if not isinstance(sources,list) or not sources or any(x not in SOURCES for x in sources):raise ValueError("至少选择一个数据库入口")
    required=d.get("required",[])
    if not isinstance(required,list) or not required or any(x not in GATES for x in required):raise ValueError("至少选择一个初筛条件")
    limit=d.get("limit",3)
    if type(limit)!=int or not 1<=limit<=10:raise ValueError("每来源最多1–10条候选")
    raw=d.get("ids","")
    if not isinstance(raw,str):raise ValueError("Invalid IDs")
    ids=list(dict.fromkeys(re.split(r"[,;\s，；]+",raw.strip()))) if raw.strip() else []
    if len(ids)>10 or any(not canonical(x)[0] for x in ids):raise ValueError("仅支持最多10个合法 accession/DOI")
    if type(d.get("matrix",True))!=bool:raise ValueError("Invalid matrix option")
    return query,list(dict.fromkeys(sources)),list(dict.fromkeys(required)),limit,ids,d.get("matrix",True)
def files():
    results=[]
    for p in sorted(OUTPUT.glob("v2_*.json"),key=lambda p:p.stat().st_mtime,reverse=True):
        try:
            r=json.loads(p.read_text(encoding="utf8"))
            if not str(r.get("version","")).startswith("v2.") or not p.with_suffix(".html").is_file():continue
            results.append((p.stem,r["query"],len(r["studies"]),r["created_at"]))
        except (OSError,ValueError,KeyError,TypeError):continue
    return results
def runner(args,stem):
    query,sources,required,limit,ids,matrix=args
    out=OUTPUT/(stem+".json")
    cmd=[sys.executable,"-u",str(ROOT/"v2_pipeline.py"),"--query",query,"--sources",*sources,"--require",*required,"--limit",str(limit),"--out",str(out)]
    if ids:cmd+=["--ids",*ids]
    if not matrix:cmd+=["--metadata-only"]
    try:
        with subprocess.Popen(cmd,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf8",errors="replace",env={**os.environ,"PYTHONIOENCODING":"utf8"}) as p:
            for line in p.stdout:
                line=line.strip()
                with LOCK:
                    JOB["log"]=(JOB["log"]+[line])[-120:]
                    try:ev=json.loads(line)
                    except ValueError:continue
                    if ev.get("event")=="source":JOB["sources"].append(ev)
                    elif ev.get("event")=="stage":JOB["stage"]=ev["stage"];JOB["total"]=ev.get("total",0)
                    elif ev.get("event")=="study":JOB["studies"].append(ev);JOB["completed"]+=1
            if p.wait()!=0:raise RuntimeError("Pipeline failed; see execution log")
        if not out.with_suffix(".html").exists():raise RuntimeError("Report not produced")
        with LOCK:JOB.update(state="done",stage="done",report="/reports/"+stem+".html")
    except Exception as ex:
        with LOCK:JOB.update(state="error",error=str(ex))
def start(args):
    with LOCK:
        if JOB["state"]=="running":raise RuntimeError("已有运行任务")
        stem="v2_web_"+datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid.uuid4().hex[:6]
        JOB.clear();JOB.update(state="running",stage="discover",sources=[],studies=[],log=[],total=0,completed=0,report=None,source_total=len(args[1]))
    threading.Thread(target=runner,args=(args,stem),daemon=True).start()
def home():
    sources=''.join(f'<label class="choice"><input type="checkbox" name="source" value="{k}" checked><span><b>{e(v[0])}</b><small>{e("原库入口" if v[2]=="primary" else "发现索引")}</small></span></label>' for k,v in SOURCES.items())
    gates=''.join(f'<label class="choice gate"><input type="checkbox" name="gate" value="{k}" {"checked" if k in ("human","blood","lcms") else ""}><span>{e(v)}</span></label>' for k,v in GATES.items())
    old=''.join(f'<tr><td>{e(q)}</td><td>{n}</td><td>{e(dt)}</td><td><a href="/reports/{e(stem)}.html">查看结果 ↗</a></td></tr>' for stem,q,n,dt in files()) or '<tr><td colspan="4">暂无V2报告</td></tr>'
    body=f"""<style>.layout{{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,.8fr);gap:18px}}.source-grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}}.choice{{display:flex;gap:10px;align-items:flex-start;padding:12px;border:1px solid #dce5e9;background:#f7fafb;border-radius:9px;font-weight:400}}.choice input{{margin-top:4px;accent-color:#147c72}}.choice small{{display:block;color:#667b86}}.gate-grid{{display:flex;gap:8px;flex-wrap:wrap}}.gate{{padding:8px 10px}}.query{{width:100%;font-size:18px!important}}.stages{{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin:16px 0}}.step{{background:#edf2f4;border-radius:8px;padding:10px;font-size:12px;color:#667b86}}.step.active{{background:#dceeea;color:#176c64;font-weight:700}}.source-state{{display:flex;justify-content:space-between;gap:10px;padding:8px 0;border-bottom:1px solid #dce5e9}}.run-metric{{font-size:25px;font-weight:700}}.muted-note{{font-size:12px;color:#667b86}}@media(max-width:900px){{.layout{{grid-template-columns:1fr}}}}</style>
<div class="layout"><section class="panel"><h2>01 研究需求</h2><p class="muted">38项指标：找到对应信息记1，本次未找到记0。不判断质量；研究范围初筛与信息存在性分开。</p><form id="job-form"><label for="query">搜索关键词（常见中英文均可）</label><p><input class="query" id="query" type="text" value="plasma metabolomics" maxlength="300" required></p><div class="toolbar"><button type="button" class="secondary preset" data-query="plasma metabolomics">血浆代谢组</button><button type="button" class="secondary preset" data-query="pregnancy metabolomics">孕期代谢组</button><button type="button" class="secondary preset" data-query="exposome exposure metabolomics">暴露组</button></div><h3>检索来源</h3><div class="source-grid">{sources}</div><h3>必要初筛条件</h3><div class="gate-grid">{gates}</div><p class="muted-note">三项默认门槛不等于质量合格。可选MS2为采集描述，绝对定量需要校准证据；未知保留待确认。</p><h3>运行设置</h3><div class="toolbar"><label for="limit">每个来源候选上限</label><select id="limit"><option>1</option><option>2</option><option selected>3</option><option>5</option><option>10</option></select><label><input id="matrix" type="checkbox" checked> 探测Workbench数值表</label></div><label for="ids">可选：指定已知 Study ID / DOI</label><p><input id="ids" type="text" placeholder="ST001430, MTBLS1234, MSV000..."></p><button id="start">开始跨库检索与筛选</button></form></section>
<section class="panel"><h2>02 运行状态</h2><div class="stages"><div class="step" data-stage="discover">01 多库发现</div><div class="step" data-stage="verify">02 核查与匹配</div><div class="step" data-stage="done">03 报告</div></div><p id="state" aria-live="polite">尚未开始</p><div class="run-metric" id="progress-text">0 / 0</div><progress id="progress" max="1" value="0"></progress><h3>来源进度</h3><div id="source-states"></div><h3>已核查数据集</h3><div id="study-states"></div><div class="toolbar"><a class="btn" id="result" hidden>打开筛选结果报告 ↗</a><button class="secondary" id="refresh" type="button">刷新历史</button></div><details><summary>执行日志</summary><pre id="log"></pre></details><p class="muted-note">有界检索；接口失败或仅索引线索会明确记录。不会下载原始谱图。</p></section></div>
<section class="panel"><h2>历史V2报告</h2><div class="scroll"><table><thead><tr><th>查询</th><th>去重候选</th><th>时间 UTC</th><th>报告</th></tr></thead><tbody>{old}</tbody></table></div></section>"""
    js="""
const token=TOKEN_PLACEHOLDER, names=NAMES_PLACEHOLDER, q=id=>document.getElementById(id), all=s=>[...document.querySelectorAll(s)];
function line(host,label,value){const r=document.createElement('div');r.className='source-state';const a=document.createElement('span'),b=document.createElement('b');a.textContent=label;b.textContent=value;r.append(a,b);host.append(r)}
async function poll(){try{const r=await fetch('/api/status',{cache:'no-store'}),j=await r.json();q('start').disabled=j.state==='running';q('state').textContent=({idle:'尚未开始',running:'正在执行',done:'运行完成',error:'运行失败'}[j.state]||j.state)+(j.error?' · '+j.error:'');all('[data-stage]').forEach(x=>x.classList.toggle('active',x.dataset.stage===j.stage));let n=j.stage==='discover'?j.sources.length:j.completed,m=j.stage==='discover'?j.source_total:j.total;q('progress').max=m||1;q('progress').value=n||0;q('progress-text').textContent=(n||0)+' / '+(m||0);q('source-states').replaceChildren();for(const x of j.sources)line(q('source-states'),names[x.source]||x.source,(x.status==='ok'?'候选 '+x.selected:'失败'));q('study-states').replaceChildren();for(const x of j.studies.slice(-8))line(q('study-states'),x.id,({in_scope:'通过',out_of_scope:'未通过',review:'待确认'}[x.eligibility]));q('log').textContent=j.log.join('\n');q('result').hidden=!j.report;if(j.report)q('result').href=j.report}catch(e){q('state').textContent='连接失败：'+e.message}}
q('job-form').onsubmit=async ev=>{ev.preventDefault();q('start').disabled=true;try{const r=await fetch('/api/run',{method:'POST',headers:{'Content-Type':'application/json','X-Dashboard-Token':token},body:JSON.stringify({query:q('query').value,sources:all('[name=source]:checked').map(x=>x.value),required:all('[name=gate]:checked').map(x=>x.value),limit:Number(q('limit').value),ids:q('ids').value,matrix:q('matrix').checked})});const d=await r.json();if(!r.ok)throw Error(d.error);poll()}catch(e){q('state').textContent=e.message;q('start').disabled=false}};
all('.preset').forEach(b=>b.onclick=()=>q('query').value=b.dataset.query);q('refresh').onclick=()=>location.reload();poll();setInterval(poll,1500);
""".replace("TOKEN_PLACEHOLDER",json.dumps(TOKEN)).replace("NAMES_PLACEHOLDER",json.dumps({k:v[0] for k,v in SOURCES.items()},ensure_ascii=False))
    return page("AutoResearch V2 · 运行工作台",body,js,"<p>跨数据库发现 / 自定义初筛条件 / 38项指标 / 本地可视化</p>")
class Handler(BaseHTTPRequestHandler):
    def valid(self):return self.headers.get("Host") in (f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}")
    def send(self,status,data,mime="application/json; charset=utf-8"):
        self.send_response(status);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(data)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer");self.send_header("X-Frame-Options","DENY");self.send_header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'");self.end_headers();self.wfile.write(data)
    def obj(self,status,d):self.send(status,json.dumps(d,ensure_ascii=False).encode("utf8"))
    def do_GET(self):
        if not self.valid():return self.obj(403,{"error":"Local host only"})
        path=urlsplit(self.path).path
        if path=="/":return self.send(200,home().encode("utf8"),"text/html; charset=utf-8")
        if path=="/api/status":
            with LOCK:d=json.loads(json.dumps(JOB))
            return self.obj(200,d)
        if re.fullmatch(r"/reports/v2_[A-Za-z0-9_-]+\.(html|json|csv|xlsx)",path):
            p=OUTPUT/path.rsplit("/",1)[1]
            try:
                r=json.loads(p.with_suffix(".json").read_text(encoding="utf8"))
                if not str(r["version"]).startswith("v2."):raise ValueError()
                mime={".html":"text/html; charset=utf-8",".json":"application/json; charset=utf-8",".csv":"text/csv; charset=utf-8",".xlsx":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}[p.suffix]
                return self.send(200,p.read_bytes(),mime)
            except (OSError,ValueError,KeyError):pass
        self.obj(404,{"error":"Not found"})
    def do_POST(self):
        if not self.valid() or self.headers.get("X-Dashboard-Token")!=TOKEN:return self.obj(403,{"error":"Invalid local request"})
        if urlsplit(self.path).path!="/api/run":return self.obj(404,{"error":"Not found"})
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=8192 or self.headers.get_content_type()!="application/json":raise ValueError("Invalid request")
            args=validate(json.loads(self.rfile.read(n)));start(args);self.obj(202,{"state":"running"})
        except (ValueError,TypeError,AttributeError) as ex:self.obj(400,{"error":str(ex)})
        except RuntimeError as ex:self.obj(409,{"error":str(ex)})
    def log_message(self,fmt,*args):
        if not self.path.startswith("/api/status"):super().log_message(fmt,*args)
def main():
    p=argparse.ArgumentParser();p.add_argument("--port",type=int,default=8766);p.add_argument("--no-open",action="store_true");a=p.parse_args()
    OUTPUT.mkdir(exist_ok=True);server=ThreadingHTTPServer(("127.0.0.1",a.port),Handler);u=f"http://127.0.0.1:{a.port}/";print("AutoResearch V2:",u,flush=True)
    if not a.no_open:webbrowser.open(u)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=="__main__":main()
