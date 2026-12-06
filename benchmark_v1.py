"""Compare predeclared development reference checks against a pipeline report."""
import argparse,json
from pathlib import Path

def compare(report,reference):
    studies={s["study_id"]:s for s in report["studies"]}
    details=[]
    for sid,checks in reference["studies"].items():
        actual={c["id"]:c["status"] for c in studies.get(sid,{}).get("checks",[])}
        for ident,expected in checks.items():
            got=actual.get(ident,"missing")
            details.append({"study_id":sid,"id":ident,"expected":expected,"actual":got,"match":expected==got})
    return {"scope":reference.get("scope"),"matched":sum(r["match"] for r in details),"total":len(details),"details":details}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--reference",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    load=lambda p:json.loads(p.read_text(encoding="utf-8-sig"))
    r=compare(load(a.report),load(a.reference))
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open("x",encoding="utf8") as f:json.dump(r,f,ensure_ascii=False,indent=2)
    print("Reference checks:",r["matched"],"/",r["total"])
    for d in r["details"]:
        if not d["match"]:print(d)
