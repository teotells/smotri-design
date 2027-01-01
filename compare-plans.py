"""Run the same briefs in two trusted source trees. Private export for blind.py plans."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

def extract(root,brief):
    cmd=root/"skills/smotri-design/scripts/design.py"
    p=subprocess.run([sys.executable,"-B",str(cmd.resolve()),"plan",brief,"--json"],
                     capture_output=True,encoding="utf8",timeout=45,cwd=root)
    if p.returncode:raise ValueError(brief+"\n"+p.stderr[:400])
    result=json.loads(p.stdout)
    art=result["art"]
    return dict(kit=art["kit"],references=[r["id"] for r in result["references"]],
                proposals=[{k:idea[k] for k in ("title","scene","mobile","continuation","risk")} for idea in art["ideas"]])

def capture(left,right,dest,suite):
    dest.mkdir()
    tasks=json.loads((Path(__file__).resolve().parent/"skills/smotri-design/references"/(suite+".json")).read_text(encoding="utf8"))
    for folder,repo in (("old",left),("new",right)):
        (dest/folder).mkdir()
        for key,brief,*_ in tasks:
            data=extract(repo,brief)
            (dest/folder/(key+".json")).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
            print(folder,key,data["kit"],*data["references"],flush=True)
    for key,*_ in tasks:
        def side(name):
            return json.loads((dest/name/(key+".json")).read_text(encoding="utf8"))
        a,b=side("old"),side("new")
        print(key,"Изменены поля",*[k for k in a if a[k]!=b[k]])

if __name__=="__main__":
    parser=argparse.ArgumentParser(description="Два доверенных дерева кода и путь к новой папке")
    for key in ("left","right","dest"):parser.add_argument(key,type=Path)
    parser.add_argument("--suite",choices=("benchmarks","transfer"),default="benchmarks")
    a=parser.parse_args()
    try:capture(a.left,a.right,a.dest,a.suite)
    except (ValueError,OSError,subprocess.TimeoutExpired) as exc:parser.error(str(exc))
