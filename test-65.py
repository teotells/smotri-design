"""Offline 4.1–6.5 tests. SMOTRI_CLIP optionally enables local text/image model verification."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

S=Path(__file__).resolve().parent/"skills/smotri-design/scripts"
sys.path.insert(0,str(S))
import blind,brand,craft,design,frames,lab,memory,review,vision

class Release(unittest.TestCase):
    def setUp(self):
        sandbox=TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.base=Path(sandbox.name)
        self.b=craft.read(lab.ROOT/"sample-brand.json")
        self.pref={"id":"n1","scope":"brand","context":"volna-demo","kit":"landing","status":"confirmed",
                   "facet":"light","when":["сайт"],"except":["афиша"],"before":"Неон",
                   "after":"Рассеянный свет","reason":"Виден край предмета."}

    def cli(self,*args,fail=False):
        proc=subprocess.run([sys.executable,"-B",str(S/"design.py"),*map(str,args),"--json"],
            cwd=self.base,encoding="utf8",capture_output=True,timeout=45)
        self.assertNotIn("Traceback",proc.stderr)
        self.assertEqual(proc.returncode,2 if fail else 0,proc.stderr)
        if not fail:return json.loads(proc.stdout)

    def test_provenance(self):
        records=[frames.record(r) for r in design.load("atlas")["references"]]
        self.assertEqual(len(records),170)
        self.assertTrue(all(r["observation"] and r["field"] in ("observation","layout") for r in records))

    def test_financial(self):
        def find(q):return self.cli("find",q,"--screen","--evidence")
        d=find("выбор виртуальной карты")
        self.assertEqual(d["visible"][0]["id"],"LE278")
        self.assertTrue(d["related"])
        cash=find("снятие наличных")
        self.assertFalse(cash["visible"])
        self.assertTrue(cash["related"] and cash["gap"])
        self.assertFalse(frames.card_intent("карта города"))
        self.assertFalse(frames.card_intent("карточка товара"))

    def test_lab(self):
        self.assertEqual(len({v["url"] for v in lab.rows("sources")}),40)
        self.assertEqual(len({v["group"] for v in lab.rows("sources")}),11)
        rows=list(lab.studies())
        self.assertEqual(len({v["id"] for v in rows}),30)
        self.assertTrue(all(len(r["observed"])==2 and r["check"] and all(p["url"].startswith("http") for p in r["observed"]) for r in rows))
        pairs=lab.cases()
        self.assertEqual(len({p["task"] for p in pairs}),100)
        self.assertTrue(all(p["reason"] and p["exception"] for p in pairs))
        self.assertEqual(len({p["group"] for p in pairs}),10)
        self.assertEqual({p["kit"] for p in lab.rows("craft")},{k["id"] for k in design.load("kits")})
        self.assertNotIn("/*DATA*/",lab.album(10))

    def test_directing(self):
        q="Лендинг. Сравнить две виртуальные карты для подписок и поездок. Снятие наличных в банкомате."
        d=self.cli("plan",q,"--art-only")
        self.assertEqual(d["version"],"7.0")
        self.assertEqual([a["role"] for a in d["anchors"]],["задача","приём","граница"])
        self.assertEqual(len(d["reviewSheet"]),7)
        self.assertEqual(len({i["direction"]["geometry"] for i in d["ideas"]}),3)
        self.assertTrue(any("банкомат" in s["subject"] for s in d["seriesPlan"]["shots"]))
        self.assertIn("practice",d["research"])
        self.assertTrue(d["research"]["studies"])
        data={"query":q,"surface":"landing","avoid":["фото","стоимость","цены"],"motion":{"mode":"static"}}
        f=self.base/"input.json";f.write_text(json.dumps(data))
        d=self.cli("plan","--brief",f,"--art-only")
        self.assertFalse(any(s["prompt"] for s in d["seriesPlan"]["shots"]))
        self.assertTrue(all(len(i["direction"]["motion"]["phases"])==1 for i in d["ideas"]))
        self.assertFalse(any("цены" in i["mobile"] or "стоимост" in i["title"].lower() for i in d["ideas"]))

    def test_task_before_style(self):
        q="Админка. Массовая печать пропусков из партии сотрудников с исключениями"
        d=self.cli("plan",q,"--kit","admin","--compact")
        self.assertEqual(d["fit"].get("alternative",d["fit"]["first"]),"admin-batch")
        pinned=self.cli("plan",q,"--route","admin-live","--compact")
        self.assertEqual(pinned["fit"]["inspect"],"admin-live")

    def test_custom(self):
        path=self.base/"own.json"
        path.write_text('{"title":"abc"}')
        self.cli("plan","лендинг","--idea",path,fail=True)
        path.write_text(json.dumps({k:k for k in "title first geometry proof next mobile abandon".split()}))
        d=self.cli("plan","лендинг","--compact","--idea",path)
        self.assertFalse(d["independent"]["approval"])

    def test_consent(self):
        f=self.base/"choices.jsonl"
        with self.assertRaises(ValueError):memory.edit(f,False,self.pref)
        self.assertFalse(f.exists())
        memory.edit(f,True,self.pref)
        self.assertEqual(f.stat().st_mode&0o777,0o600)
        with self.assertRaises(ValueError):memory.edit(f,True,dict(self.pref,id="n2"))
        link=self.base/"link";link.symlink_to(f)
        with self.assertRaises(ValueError):memory.records(link)
        memory.edit(f,True,forget="n1")
        self.assertEqual(memory.records(f),[])

    def test_context(self):
        allrows=[self.pref,dict(self.pref,id="t2",after="Другой свет"),
                 dict(self.pref,id="p2",scope="project",after="Зелёный фон",context="p"),
                 dict(self.pref,id="t3",status="hypothesis",after="Эффекты")]
        def chosen(c,text="сайт",avoid=""):
            return [r["id"] for r in memory.choose(allrows,"landing",c,text,avoid)["use"]]
        c={"brand":"volna-demo"}
        self.assertEqual(chosen(c),["t2"])
        self.assertEqual(chosen(dict(c,project="p")),["p2"])
        self.assertFalse(chosen({"brand":"another"}))
        self.assertFalse(chosen(c,"сайт афиша"))
        self.assertFalse(chosen(c,avoid="без света"))

    def test_case_recall(self):
        item=dict(self.pref,example=dict(source="task",rejected="1.png",accepted="2.png",limit="Не для пиктограмм"))
        f=self.base/"study.jsonl"
        memory.edit(f,True,item)
        saved=memory.records(f)
        self.assertEqual(memory.choose(saved,"landing",{"brand":"volna-demo"},"сайт","")["example"]["accepted"],"2.png")
        self.assertIsNone(memory.choose(saved,"icons",{"brand":"volna-demo"},"сайт","")["example"])

    def test_integration(self):
        f=self.base/"choices.jsonl";memory.edit(f,True,self.pref)
        path=self.base/"hits.json"
        path.write_text(json.dumps(dict(schema="smotri-neighbors-1",results=[dict(file="one.jpg",region="left")])))
        flags=["--memory",f,"--brand",lab.ROOT/"sample-brand.json","--vision",path]
        d=self.cli("plan","сайт студии","--kit","landing","--channel","email","--art-only",*flags)
        self.assertEqual(d["memory"]["use"][0]["id"],"n1")
        self.assertEqual(d["research"]["local"][0]["file"],"one.jpg")
        self.assertEqual(d["ideas"][0]["direction"]["motion"]["maxMs"],0)
        self.assertIn("край",d["ideas"][0]["direction"]["preferences"][0])
        self.assertEqual(d["seriesPlan"]["shots"][0]["light"],self.b["light"])
        self.cli("plan","сайт","--brand-id","another",*flags,fail=True)
        self.cli("plan","сайт","--memory",f,fail=True)

    def test_brand(self):
        self.assertEqual(brand.ratio("#FFFFFF","#000000"),21)
        self.assertEqual(len(brand.plan(self.b)["channels"]),7)
        self.assertTrue(all(not r["maxMs"] for r in brand.plan(self.b,True)["channels"].values()))
        self.assertIn("prefers-reduced-motion",brand.css(self.b))
        bad=deepcopy(self.b);bad["colors"]["ink"]="#eeeeee"
        self.assertFalse(brand.audit(bad)["ok"])
        with self.assertRaises(ValueError):brand.css(bad)
        bad=deepcopy(self.b);bad["fonts"]["display"]=";}"
        with self.assertRaises(ValueError):brand.css(bad)

    def test_drift(self):
        b=self.b
        spec={}
        for k,channel in brand.plan(b)["channels"].items():
            spec[k]=dict(logo=channel["logo"],width=100,clear=.3,pair=channel["pair"],colors=b["colors"],
                         font=channel["font"],weight=400,signature=b["signature"],voice=b["voice"],
                         light=None,materials=None,duration=channel["maxMs"],gesture=channel["motion"])
        self.assertTrue(brand.audit(b,spec)["ok"])
        spec["app"]["font"]="Another"
        spec["avatar"]["logo"]=b["logo"]["full"]
        spec["email"]["duration"]=450
        self.assertEqual({r["field"] for r in brand.audit(b,spec)["issues"]},{"font","logo","duration","gesture"})

    def test_repeat(self):
        obs=dict(schema="smotri-observation-1",width=390,height=844,state="ready",measured={"cost":[{},{}]},issues=[])
        before=dict(obs,issues=[dict(code="fold",at="cost[1]",bottom=863)])
        self.assertEqual(review.compare(obs,before)["cleared"],["fold/cost[1]"])
        for patch in ({"state":"open"},{"width":1440},{"measured":{"cost":[{}]}}):
            with self.assertRaises(ValueError):review.compare(dict(obs,**patch),before)
        notes=dict(obs,items=[dict(id="x",frame="a.png",at="bottom",role=review.MENTORS[2],source="model",
            evidence="missing",impact="unclear",tryChange="move",test="repeat",priority="P1")])
        self.assertEqual(len(review.compare(obs,notes=notes)["unchecked"]),6)

    def test_blind(self):
        for folder in ("a","b"):
            f=self.base/folder;f.mkdir()
            for key,*_ in blind.tasks():
                row={k:"</script> "+folder for k in ("title","scene","mobile","continuation","risk")}
                (f/(key+".json")).write_text(json.dumps(dict(proposals=[row])))
        page,key=blind.make(self.base/"a",self.base/"b","plans")
        self.assertEqual(len(blind.tasks("transfer")),12)
        self.assertEqual(page.count("</script>"),1)
        self.assertEqual(list(key["order"].values()).count("B"),6)
        self.assertNotIn('"expected"',page)
        self.assertEqual(blind.score(key,[])["ballots"],0)
        vote=dict(schema=blind.VOTE,anonymous="fixture",session=key["session"],
                  answers={"A01":{"clear":key["order"]["A01"],"detail":"tie"}})
        result=blind.score(key,[vote])["counts"]
        self.assertEqual(result["clear"]["left"],1)
        self.assertEqual(result["detail"]["tie"],1)
        self.assertEqual(result["detail"]["skipped"],11)
        with self.assertRaises(ValueError):blind.score(key,[vote,vote])
        with self.assertRaises(ValueError):blind.score(key,[dict(vote,session="wrong")])

    def test_vision(self):
        try:from PIL import Image;import numpy
        except ImportError:self.skipTest("Нужны Pillow и numpy")
        for name,color,x in (("a","black",0),("b","red",0),("c","black",64)):
            im=Image.new("RGB",(128,128),"white");im.paste(color,(x,20,x+64,110));im.save(self.base/(name+".png"))
        db=vision.build(self.base,True)
        self.assertEqual(len(db["items"]),15)
        hit=vision.search(db,query=self.base/"a.png",areas="full")["results"]
        self.assertEqual([r["file"] for r in hit],["a.png","b.png","c.png"])
        with self.assertRaises(ValueError):vision.search(db,text="unknown")
        with self.assertRaises(ValueError):vision.region(im,[0,.3,2,1])
        for key,*_ in blind.tasks():(self.base/(key+".png")).write_bytes((self.base/"a.png").read_bytes())
        page,secret=blind.make(self.base,self.base,"screens")
        self.assertEqual(len(secret["same"]),12)
        self.assertIn("data:image/png",page)
        if os.getenv("SMOTRI_CLIP"):
            model=vision.Clip(os.environ["SMOTRI_CLIP"])
            vec=model.encode(text="a red square")
            self.assertEqual(len(vec),512)
            with self.assertRaises(ValueError):vision.search(db,text="a box",model=model)
            self.assertEqual(len(model.encode(image=im)),512)

if __name__=="__main__":unittest.main(verbosity=2)
