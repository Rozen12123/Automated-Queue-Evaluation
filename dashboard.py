"""Loopback-only browser interface for AutoResearch. Python standard library server."""
import argparse
import json
import mimetypes
import re
import secrets
import subprocess
import sys
import threading
import uuid
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from dashboard_report import e, page, generate

ROOT=Path(__file__).resolve().parent
OUTPUT=ROOT/"outputs"
TOKEN=secrets.token_urlsafe(24)
LOCK=threading.Lock()
JOB={"state":"idle","log":[],"completed":0,"total":0,"report":None}
MAX_STUDIES=10


def validate_input(data):
    if not isinstance(data,dict) or not isinstance(data.get("studies"),str):
        raise ValueError("请输入 Study ID")
    ids=list(dict.fromkeys(x.upper() for x in re.split(r"[,;\s，；]+",data["studies"].strip()) if x))
    if not 1<=len(ids)<=MAX_STUDIES or any(not re.fullmatch(r"ST\d{6}",x) for x in ids):
        raise ValueError("输入1–10个合法的 Study ID，例如 ST001430")
    calls=data.get("calls",2)
    if type(calls) is not int or not 0<=calls<=10:raise ValueError("模型调用次数必须为0–10")
    return ids,calls


def report_files():
    found=[]
    for p in sorted(OUTPUT.glob("*.json"),key=lambda p:p.stat().st_mtime,reverse=True):
        if not re.fullmatch(r"[A-Za-z0-9_-]+",p.stem):continue
        try:
            r=json.loads(p.read_text(encoding="utf8"))
            if not str(r.get("version","")).startswith(("v1.0","v1.1","v1.2","v1.3","v1.4","v1.5","v1.6")) or not r.get("studies"):continue
            if (not p.with_suffix(".html").exists() or not p.with_suffix(".csv").exists()) and not str(r.get("version","")).startswith(("v1.2","v1.3","v1.4","v1.5","v1.6")):generate(p)
            if not p.with_suffix(".html").exists():continue
            found.append((p.stem,r.get("created_at"),len(r["studies"]),r.get("version","")))
        except (OSError,ValueError,KeyError,TypeError,AttributeError):continue
    return found


def run_job(ids,calls,stem,mode="screening"):
    out=OUTPUT/(stem+".json")
    cmd=[sys.executable,"-u",str(ROOT/("screening.py" if mode=="screening" else "pipeline_v1.py")),"--studies",*ids,"--out",str(out)]
    if mode=="evaluation":cmd+=["--max-llm-calls",str(calls)]
    try:
        with subprocess.Popen(cmd,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                              text=True,encoding="utf-8",errors="replace",env={**__import__("os").environ,"PYTHONIOENCODING":"utf-8"}) as p:
            for line in p.stdout:
                line=line.rstrip()
                with LOCK:
                    JOB["log"]=(JOB["log"]+[line])[-100:]
                    if re.match(r"^ST\d{6} \{",line):JOB["completed"]=min(JOB["total"],JOB["completed"]+1)
            code=p.wait()
        if code!=0:raise RuntimeError(f"Pipeline exit code {code}; check log")
        result=out.with_suffix(".html") if mode=="screening" else generate(out)
        if not result.is_file():raise RuntimeError("Report was not generated")
        with LOCK:
            JOB.update(state="done",completed=len(ids),report="/reports/"+result.name)
    except Exception as ex:
        with LOCK:
            JOB.update(state="error",error=str(ex))


def start_job(ids,calls,mode="screening"):
    with LOCK:
        if JOB["state"]=="running":raise RuntimeError("已有评价任务正在运行")
        stem=("screen_web_" if mode=="screening" else "v1_web_")+datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid.uuid4().hex[:6]
        JOB.clear();JOB.update(state="running",log=[],completed=0,total=len(ids),report=None,studies=ids)
    threading.Thread(target=run_job,args=(ids,calls,stem,mode),daemon=True).start()


def home():
    old=report_files()
    links=''.join(f'<tr><td>{e(stem)}</td><td>{e(date)}</td><td>{n}</td><td>{e(version)}</td><td><a href="/reports/{e(stem)}.html">打开评价报告 ↗</a></td></tr>' for stem,date,n,version in old) or '<tr><td colspan="5">暂无报告</td></tr>'
    body=f"""
<section class="panel"><h2>新建在线评价</h2><p class="muted">只需要输入 Metabolomics Workbench 的 Study ID，程序自动访问在线资料。无需手动下载研究文件。</p>
<form id="job-form"><label for="studies">研究编号（以逗号、空格或换行分隔）</label><div class="toolbar"><input id="studies" type="text" value="ST002151" required><label for="mode">运行模式</label><select id="mode"><option value="screening" selected>38项信息存在性筛选（1/0）</option><option value="evaluation">旧版详细评价（可选）</option></select><label for="calls">详细评价 Qwen 调用次数</label><select id="calls"><option value="0">0 · 仅规则</option><option value="1">1</option><option value="2" selected>2 · 默认</option><option value="4">4</option><option value="10">10</option></select><button id="start">开始评价</button></div></form>
<div class="toolbar"><button class="secondary" id="demo">加载六个示例</button><a href="https://www.metabolomicsworkbench.org/" target="_blank" rel="noopener noreferrer">前往 Workbench 查找研究 ↗</a></div><p class="note">默认基础筛选：研究对象和样本基质有信息，检测平台必须为LC-MS才通过；在线数据库与明确关联论文中，38项指标找到对应信息记1，本次未找到记0；不评价质量、不调用大模型。旧版详细评价仅供历史对照。</p></section>
<section class="panel"><h2>运行状态</h2><p id="state" aria-live="polite">尚未开始</p><progress id="progress" value="0" max="1"></progress><pre id="log" hidden></pre><div class="toolbar"><a id="result" class="btn" hidden>查看本次完整评价报告 ↗</a><button id="refresh" class="secondary" type="button">刷新历史报告</button></div></section>
<section class="panel"><h2>历史评价报告</h2><div class="scroll"><table><thead><tr><th>报告文件</th><th>创建时间（UTC）</th><th>研究数</th><th>报告类型</th><th>操作</th></tr></thead><tbody>{links}</tbody></table></div><p class="muted">报告包含图表、逐项信息状态、可点击证据、原始数据来源及 HTML / CSV / JSON / Excel 本地文件。</p></section>
"""
    script="""
const token=TOKEN_PLACEHOLDER;const mode=document.getElementById("mode"),calls=document.getElementById("calls");function toggleCalls(){calls.disabled=mode.value==="screening";}mode.addEventListener("change",toggleCalls);toggleCalls();const form=document.getElementById('job-form'), start=document.getElementById('start'), state=document.getElementById('state'), progress=document.getElementById('progress'), log=document.getElementById('log'), result=document.getElementById('result');
async function poll(){try{const res=await fetch('/api/status',{cache:'no-store'});const j=await res.json();start.disabled=j.state==='running';progress.max=j.total||1;progress.value=j.completed||0;log.hidden=!j.log.length;log.textContent=j.log.join('\n');log.scrollTop=log.scrollHeight;state.textContent=({idle:'尚未开始',running:'正在在线检索和评价',done:'评价完成',error:'运行失败'}[j.state]||j.state)+' · '+(j.completed||0)+'/'+(j.total||0)+(j.error?' · '+j.error:'');result.hidden=!j.report;if(j.report)result.href=j.report;}catch(err){state.textContent='本地服务连接失败：'+err.message;}}
form.addEventListener('submit',async ev=>{ev.preventDefault();start.disabled=true;try{const res=await fetch('/api/run',{method:'POST',headers:{'Content-Type':'application/json','X-Dashboard-Token':token},body:JSON.stringify({studies:document.getElementById('studies').value,calls:Number(document.getElementById('calls').value),mode:document.getElementById('mode').value})});const j=await res.json();if(!res.ok)throw Error(j.error);await poll();}catch(err){state.textContent=err.message;start.disabled=false;}});
document.getElementById('demo').onclick=()=>document.getElementById('studies').value='ST002773, ST001430, ST002351, ST002331, ST000763, ST002081';document.getElementById('refresh').onclick=()=>location.reload();poll();setInterval(poll,1500);
""".replace("TOKEN_PLACEHOLDER",json.dumps(TOKEN))
    return page("队列数据资源筛选工作台",body,script,"<p>本地科研工作台 · Metabolomics Workbench + Qwen3.5 9B</p>")


class Handler(BaseHTTPRequestHandler):
    def send_bytes(self,status,content,mime,filename=None):
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(content)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
        if filename:self.send_header("Content-Disposition",'attachment; filename="'+filename+'"')
        self.end_headers();self.wfile.write(content)

    def send_json(self,status,value):
        self.send_bytes(status,json.dumps(value,ensure_ascii=False).encode("utf8"),"application/json; charset=utf-8")

    def valid_host(self):
        return self.headers.get("Host") in (f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}")

    def do_GET(self):
        if not self.valid_host():self.send_json(403,{"error":"Local host only"});return
        path=urlsplit(self.path).path
        if path=="/":
            self.send_bytes(200,home().encode("utf8"),"text/html; charset=utf-8")
        elif path=="/api/status":
            with LOCK: data=json.loads(json.dumps(JOB))
            self.send_json(200,data)
        elif re.fullmatch(r"/reports/[A-Za-z0-9_-]+\.(html|csv|json|xlsx)",path):
            filename=path.rsplit("/",1)[1];file=OUTPUT/filename
            # Serve only outputs that belong to a verified V1 JSON report.
            try:
                report=json.loads(file.with_suffix(".json").read_text(encoding="utf8"))
                if not str(report.get("version","")).startswith(("v1.0","v1.1","v1.2","v1.3","v1.4","v1.5","v1.6")):raise ValueError("Not V1")
                if not file.is_file():raise FileNotFoundError()
                mime={".html":"text/html; charset=utf-8",".csv":"text/csv; charset=utf-8",".json":"application/json; charset=utf-8",".xlsx":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}[file.suffix]
                self.send_bytes(200,file.read_bytes(),mime,None if file.suffix==".html" else filename)
            except (OSError,ValueError,AttributeError):self.send_json(404,{"error":"Report unavailable"})
        else:self.send_json(404,{"error":"Not found"})

    def do_POST(self):
        if not self.valid_host() or self.headers.get("X-Dashboard-Token")!=TOKEN:
            self.send_json(403,{"error":"Invalid local request"});return
        if urlsplit(self.path).path!="/api/run":
            self.send_json(404,{"error":"Not found"});return
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=8192:raise ValueError("Invalid request size")
            if self.headers.get_content_type()!="application/json":raise ValueError("JSON required")
            body=self.rfile.read(n)
            ids,calls=validate_input(json.loads(body))
            mode=json.loads(body).get("mode","screening")
            if mode not in ("screening","evaluation"):raise ValueError("Invalid mode")
            start_job(ids,calls,mode)
            self.send_json(202,{"state":"running","studies":ids})
        except (ValueError,TypeError) as ex:self.send_json(400,{"error":str(ex)})
        except RuntimeError as ex:self.send_json(409,{"error":str(ex)})

    def log_message(self,fmt,*args):
        if not self.path.startswith("/api/status"):
            super().log_message(fmt,*args)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=8765)
    p.add_argument("--no-open",action="store_true")
    a=p.parse_args();OUTPUT.mkdir(exist_ok=True)
    server=ThreadingHTTPServer(("127.0.0.1",a.port),Handler)
    url=f"http://127.0.0.1:{server.server_port}/"
    print("AutoResearch Dashboard:",url,flush=True)
    if not a.no_open:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()


if __name__=="__main__":main()
