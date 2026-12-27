#!/usr/bin/env python3
"""Offline CLI regression tests. Run with python3 -B test-smotri.py [path/to/smotri-design]."""
import json
import importlib.util
from types import SimpleNamespace
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

DEFAULT = Path(__file__).resolve().parent / "skills" / "smotri-design"
SKILL = Path(sys.argv[1]).expanduser().resolve() if len(sys.argv) > 1 else DEFAULT


BRIEFS = """landing-cut|лендинг часов с макро механизма
corporate-chain|корпоративный сайт завода оборудования
commerce-source|интернет-магазин кофе премиум
checkout-return|оплата и СБП в мобильном приложении
finance-trace|история платежей
admin-desk|B2B очередь заявок для оператора
data-multiples|дашборд сравнения продаж за два периода
mobile|TMA мобильное приложение
map-points|карта пунктов выдачи и доставки
editor-time|редактор видео и монтаж звука
media-field|лонгрид об архитектуре города
portfolio-room|портфолио фотографа
culture-poster|афиша выставки стекла
brand-word|логотип школы
packaging-shelf|упаковка кофе
print-turn|обложка и развороты книги
signage-fork|навигация в аэропорту и указатели
object-grip|предметный дизайн ручки чайника
slides-decision|презентация для инвесторов
motion-state|микроанимация кнопки в корзине
immersive-inspect|3D конфигуратор изделия WebGL
game-field|игра аркада с HUD
social-steps|карусель для соцсетей
service-match|сайт отеля с выбором номера
education-lab|интерактивный тренажёр по физике
health-visit|запись к врачу в клинике
email-receipt|письмо после оплаты
ai-sources|ИИ ассистент с источниками
icons-family|набор контурных иконок
system-modes|дизайн-система с темами и токенами
service-status|личный кабинет
admin-desk|админка очереди заявок
checkout-return|checkout СБП оплата
email-digest|news email newsletter
data|dashboard for bank finance
checkout|форма оплаты
finance-water|банковская карта
email-return|письмо для подтверждения адреса
service-date|бронирование на дату
commerce-spec|интернет-магазин походного снаряжения, сравнение моделей
landing|сайт мастерской
admin-bays|канбан доска задач
brand|логотип медицинской клиники
landing|лендинг банковской карты
finance-send|перевод денег в Telegram Mini App
email|email подтверждения заказа
mobile|mobile app onboarding
editor|visual editor for data
map-points|pickup points map
signage-face|вывеска для кофейни
data|аналитическая панель банка
checkout|платежная форма СБП
corporate|корпоративный сайт для IT компании
commerce-repeat|оптовый магазин кофе B2B
education-path|платформа обучения с прогрессом курса
health-record|мобильное приложение с результатами анализов пациента"""


class SmotriCLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = json.loads((SKILL / "references" / "atlas.json").read_text(encoding="utf-8"))

    def setUp(self):
        tmp = TemporaryDirectory(prefix="smotri cli ")
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)

    def cli(self, script, *args, failure=False, raw=False):
        proc = subprocess.run(
            [sys.executable, "-B", str(SKILL / "scripts" / (script + ".py")), *map(str, args)],
            cwd=self.work, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, encoding="utf-8", timeout=30, check=False)
        message = f"{script} {args}\n{proc.stderr}\n{proc.stdout[:600]}"
        self.assertEqual(proc.returncode, 2 if failure else 0, message)
        self.assertNotIn("Traceback", proc.stderr, message)
        if failure:
            self.assertTrue(proc.stderr.strip(), message)
            return
        return proc.stdout.strip() if raw else json.loads(proc.stdout)

    def write(self, name, value):
        path = self.work / name
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return path

    def search(self, *args):
        return self.cli("atlas", "search", *args, "--json")

    def test_identity(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        meta = (SKILL / "agents/openai.yaml").read_text(encoding="utf-8")
        self.assertTrue(skill.startswith("---\nname: smotri-design\n"))
        self.assertIn("# Смотри дизайн\n", skill)
        self.assertIn('display_name: "Смотри дизайн"', meta)
        self.assertIn("$smotri-design", meta)
        self.assertNotIn("$smotr-design", meta + skill)
        for name in ("gallery", "compare"):
            self.assertIn("<title>Смотри дизайн", (SKILL / "references" / (name+".html")).read_text(encoding="utf-8"))

    def test_editor(self):
        text=(SKILL / "references/humanizer.md").read_text(encoding="utf-8")
        self.assertIn("humanizer.md",(SKILL / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("Embedded",text)
        for i in range(1,27):
            self.assertIn("\n%d. "%i,text)
        pairs=[line.split("|")[2:4] for line in text.splitlines() if line.startswith("| ")][1:]
        self.assertEqual(len(pairs),12)
        good=[dict(before=x.strip(),after=y.strip()) for x,y in pairs]
        good.append(dict(before="Цена 1 590 ₽ в месяц",after="1 590 ₽ в месяц",keep=["в месяц"]))
        self.assertEqual(self.cli("copycheck",self.write("copy.json",good))["issues"],[])
        original="Оплата до 12:00. За {{name}} 15,90 ₽ в день. https://example.org/a"
        bad=[dict(before=original,after=original.replace(x,y),keep=["до","в день"]) for x,y in
             [("до","с"),("12:00","12:30"),("{{name}}","{{id}}"),("₽","$"),("в день","в год"),
              ("15,90","1590"),("org/a","org/b")]]
        res=subprocess.run([sys.executable,"-B",str(SKILL/"scripts/copycheck.py")],
                           input=json.dumps(bad),capture_output=True,text=True,timeout=15)
        self.assertEqual(res.returncode,1)
        self.assertEqual([x["block"] for x in json.loads(res.stdout)["issues"]],list(range(1,len(bad)+1)))
        for data in [[],{},[{"before":"A","after":"B","keep":["X"]}]]:
            self.cli("copycheck",self.write("error.json",data),failure=True)

    def test_plain_action_labels(self):
        controls=["Инструкция Apple","Все проекты","Скачать чек"]
        original=[dict(before=a,after=a,control=True) for a in controls]
        self.assertFalse(self.cli("copycheck",self.write("labels.json",original))["issues"])
        bad=[dict(x,after=x["after"]+suffix) for x,suffix in zip(original,(" \u2197"," \u27a1\ufe0f"," ->"))]
        bad.append(dict(before="Маршрут",after="А \u2192 Б",control=True))
        proc=subprocess.run([sys.executable,"-B",str(SKILL/"scripts/copycheck.py")],
                            input=json.dumps(bad),capture_output=True,text=True,timeout=15)
        self.assertEqual(proc.returncode,1)
        issues=json.loads(proc.stdout)["issues"]
        self.assertEqual([v["block"] for v in issues],[1,2,3])
        self.assertTrue(all(x["code"]=="decorative-arrow" for x in issues))
        self.cli("copycheck",self.write("bad-role.json",[dict(original[0],control="true")]),failure=True)
        for name in ("gallery.html","compare.html"):
            self.assertNotRegex((SKILL/"references"/name).read_text(encoding="utf-8"),r"[\u2190-\u2199\u2794\u279c\u27a1]")
        self.assertIn("decorative-arrow",(SKILL/"scripts/probe.js").read_text(encoding="utf-8"))
        self.assertIn("без декоративных стрелок",self.cli("design","plan","сайт отеля","--json")["actions"])

    def test_figma_handoff(self):
        self.assertIn("references/figma.md",(SKILL / "SKILL.md").read_text(encoding="utf-8"))
        meta={"fileKey":"ExampleOnly", "version":"112", "scope":"Каталог", "behavior":"Из списка к товару",
              "frames":[dict(nodeId="11:2",width=390,state="Список"),dict(nodeId="11:3",width=1440,state="Список")]}
        original=self.write("frames.json",meta)
        out=self.cli("handoff","review",original)
        self.assertFalse(out["canImplement"])
        self.assertEqual(len(out["frames"]),2)
        self.assertIn("node-id=11-2",out["frames"][0])
        fixture=dict(decision="approved",by="fixture",source="test",digest=out["digest"])
        accepted=self.write("decision.json",fixture)
        self.assertTrue(self.cli("handoff","check",original,accepted)["canImplement"])
        for wrong in [dict(fixture,by=""),dict(fixture,source=""),dict(fixture,digest=None)]:
            self.cli("handoff","check",original,self.write("bad.json",wrong),failure=True)
        changes=[dict(meta,fileKey="another"),dict(meta,version="113"),dict(meta,frames=meta["frames"][:1]),
                 dict(meta,behavior="Сразу к оплате"),dict(meta,scope="Магазин"),
                 dict(meta,frames=[dict(meta["frames"][0],width=375), meta["frames"][1]])]
        for d,decision in [(v,fixture) for v in changes]+[(meta,dict(fixture,decision="waiting")),(meta,{})]:
            res=subprocess.run([sys.executable,"-B",str(SKILL/"scripts/handoff.py"),"check",
                                str(self.write("changed.json",d)),str(self.write("no.json",decision))],
                               capture_output=True, text=True, timeout=10)
            self.assertEqual(res.returncode,1)
            self.assertFalse(json.loads(res.stdout)["canImplement"])
        for wrong in [{},dict(meta,fileKey="example.org/x"),dict(meta,frames=[]),
                      dict(meta,frames=meta["frames"]*2),dict(meta,frames=[dict(meta["frames"][0],width=True)]),
                      dict(meta,frames=[dict(meta["frames"][0],nodeId="task")])]:
            self.cli("handoff","review",self.write("missing.json",wrong),failure=True)

    def test_book_coverage(self):
        rows=json.loads((SKILL/"references/books.json").read_text(encoding="utf-8"))
        self.assertEqual(len({r["id"] for r in rows}),213)
        self.assertEqual(len(rows),213)
        sources=[s for r in rows for s in r["sources"]]
        self.assertEqual(len({s["id"] for s in sources}),len(sources))
        self.assertTrue(all(s["level"] and s["title"] and s["url"].startswith("https://") for s in sources))
        self.assertEqual(sum(len(s.get("more",[]))for s in sources if s["id"].startswith("LE")),45)
        for stem,n in (("LE",127),("ST",62),("K",160),("B-",31)):
            self.assertEqual(sum(s["id"].startswith(stem)for s in sources),n)
        for r in rows:
            self.assertTrue(all(r[k] for k in ("apply","test","basis","topic","kits","sources")))
        for q,target in [("K168","kov-168"),("LE4747","grid"),("Мюллер-Брокманн","grid"),
                         ("ошибка формы","book-forms"),("Rocket Surgery","book-rocket")]:
            self.assertEqual(self.cli("design","books",q,"--json","--limit",1)[0]["id"],target)
        self.assertFalse(self.cli("design","books","NoSuchTextxyz","--json"))
        self.cli("design","books","--limit",0,failure=True)
        self.assertEqual(len(self.cli("design","books","--group","studio","--limit",100,"--json")),78)

    def test_local_collection(self):
        def data(name):
            return json.loads((SKILL / "references" / (name + ".json")).read_text(encoding="utf-8"))
        d=data("collection")
        kits, styles, notes, anchors=map(data,("kits","styles","studies","anchors"))
        ids={w["id"]:w for w in d["works"]}
        self.assertEqual(len(ids),len(d["works"]))
        self.assertGreaterEqual(len(ids),7621)
        self.assertEqual(set(notes),{k for k,w in ids.items() if w["image"]})
        for field in ("seen","mind","transfer","limit","test"):
            self.assertEqual(len({n[field] for n in notes.values()}),len(notes),field)
        for agency in ("QSOFT","Далее","red_mad_robot","AGIMA","AWG","CreativePeople"):
            self.assertGreaterEqual(sum(w["source"]==agency for w in ids.values()),100,agency)
        shared=self.cli("design","show","QS1CC7A8507","QS11A2B5B41","--json")
        self.assertTrue(all("AIC" in w["credit"] for w in shared))
        self.assertIn("AIC",self.cli("design","show","QS1CC7A8507",raw=True))
        self.assertEqual(set(anchors),{s["id"] for s in styles})
        picked=[r["id"]for pair in anchors.values()for r in pair]
        self.assertEqual(len(set(picked)),2*len(styles))
        self.assertTrue(all(ids[k]["image"] for k in picked))
        kid={k["id"]for k in kits}
        for k in kid:
            self.assertGreaterEqual(sum(k in s["fits"]for s in styles),2)
        for row in d["works"]:
            self.assertTrue(row["title"] and row["url"].startswith("https://"))
            self.assertTrue(set(row["kits"])<=kid,row["id"])
            self.assertTrue(set(row["details"])<=set(d["facets"]))
            self.assertEqual(bool(row["image"]),bool(row["details"]))
        self.assertEqual(sum(not w["image"]for w in ids.values()),2)
        for n in notes.values():
            self.assertEqual(set(n),{"seen","mind","transfer","limit","test"})
            self.assertTrue(all(v.strip()for v in n.values()))
        def luminance(hex_color):
            rgb=[int(hex_color[i:i+2],16)/255 for i in (1,3,5)]
            return sum(t*(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4)
                       for x,t in zip(rgb,(.2126,.7152,.0722)))
        for s in styles:
            self.assertTrue(set(s["fits"])<=kid)
            bg,fg,accent=map(luminance,s["palette"])
            for value in (fg,accent):
                self.assertGreaterEqual((max(bg,value)+.05)/(min(bg,value)+.05),4.5)
        self.assertEqual(self.cli("design","stats"),self.cli("atlas","stats")["collection"])

    def test_gallery(self):
        target=self.work/"smotri.html"
        self.cli("gallery",target,raw=True)
        doc=target.read_text(encoding="utf-8")
        self.assertIn("window.SMOTR=",doc)
        self.assertNotIn('src="library.js"',doc)
        self.assertNotIn('img-src https:',doc)
        self.assertIn('"mode":"text"',doc)
        self.cli("gallery",target,failure=True,raw=True)
        self.assertEqual(target.read_text(encoding="utf-8"),doc)
        self.cli("gallery",self.work/"a.exe",failure=True,raw=True)
        target.unlink()
        self.cli("gallery",target,"--online",raw=True)
        self.assertIn("img-src https:",target.read_text(encoding="utf-8"))
        target.unlink()

    def test_extra_screens(self):
        def read(name):
            return json.loads((SKILL/"references"/(name+".json")).read_text(encoding="utf-8"))
        more=read("screens")
        ids={w["id"] for w in read("collection")["works"] if w["image"]}
        self.assertTrue(set(more)<=ids)
        self.assertGreaterEqual(len(more),2672)
        stats=self.cli("design","stats")
        self.assertEqual(stats["extra_projects"],len(more))
        self.assertEqual(stats["extra_frames"],sum(len(g["pictures"]) for g in more.values()))
        self.assertEqual(stats["catalog_notes"],2)
        seen=set()
        for k,row in more.items():
            self.assertIn(len(row["pictures"]),[1,2],k)
            self.assertTrue(all(row[t].strip() for t in ("mind","test","transfer")),k)
            for p in row["pictures"]:
                self.assertRegex(p["file"],"^"+k+r"-[12]\.jpg$")
                self.assertNotIn(p["file"],seen)
                seen.add(p["file"])
                self.assertTrue(p["source"].startswith("https://") and p["url"].startswith("https://"))
                self.assertTrue(p["seen"] and p["role"])
                if "at" in p:self.assertGreaterEqual(p["at"],0)
        a,b,c=self.cli("design","show","LE953","LE3217","LE3257","--json")
        self.assertIn("выбор даты",a["extra"]["transfer"])
        for x in [b,c]:
            self.assertTrue(x["catalog_note"]["boundary"])
            self.assertFalse(x["study"] or x["frame"] or x["extra"])
        for opt in [["--screen"],["--frame-type","fragment"],["--pair"],["--extra"]]:
            result=self.cli("design","find","--source","lebedev",*opt,"--limit",3,"--json")
            self.assertTrue(result)
            for r in result:
                self.assertTrue(r["extra"]["pictures"])
                if opt[0]=="--screen":self.assertIn("Экран или макет интерфейса",r["extra_roles"])
                if opt[0]=="--pair":self.assertEqual(len(r["extra_roles"]),2)
                if opt[0]=="--frame-type":self.assertIn("Фрагмент интерфейса",r["extra_roles"])
        self.cli("design","find","--screen","--frame-type","graphic",failure=True)

    def test_local_design_plans(self):
        examples=[("афиша выставки стекла","culture"),("упаковка кофе","packaging"),
                  ("логотип школы","brand"),("TMA мобильное приложение","mobile"),
                  ("админка очереди заявок","admin"),("checkout СБП оплата","checkout"),
                  ("news email newsletter","email"),("личный кабинет","service"),
                  ("dashboard for bank finance","data"),("интернет-магазин кофе премиум","commerce")]
        for q,k in examples:
            w=self.cli("design","plan",q,"--json")
            self.assertEqual(w["kit"]["id"],k,q)
            self.assertIn("Figma",w["workflow"])
            self.assertEqual(len({s["id"]for s in w["directions"]}),3)
            self.assertGreaterEqual(len(w["references"]),2)
            self.assertEqual(len({b["group"] for b in w["reading"]}),2)
            self.assertTrue(all(k in b["kits"] and b["test"] for b in w["reading"]))
            self.assertTrue(all(k in s["fits"] for s in w["directions"]))
        self.assertIn("кофе",w["references"][0]["title"].lower())
        other=self.cli("design","plan",q,"--variant",2,"--json")
        self.assertNotEqual(w["directions"][0]["id"],other["directions"][0]["id"])
        example=self.cli("design","show","pc04","le3217","--json")
        self.assertTrue(example[0]["study"]["mind"])
        self.assertFalse(example[1]["elements"])
        found=self.cli("design","find","--source","awwwards","--detail","headline","--studied","--json")
        self.assertTrue(found and all(r["study"] and r["source"]=="Awwwards" for r in found))
        self.cli("design","show","bogus",failure=True)
        self.cli("design","find","--limit",0,failure=True)
        self.cli("design","plan","$$$$",failure=True)

    def test_routes(self):
        spec=importlib.util.spec_from_file_location("smotri",SKILL/"scripts/design.py")
        design=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(design)
        kits,styles,db,notes=map(design.load,("kits","styles","collection","studies"))
        records={w["id"]:w for w in db["works"]}
        self.assertTrue(all(w["kits"] for w in records.values()))
        style_index={s["id"]:s for s in styles}
        routes=[r for k in kits for r in k["routes"]]
        self.assertEqual(len(routes),4*len(kits))
        for key in ("id","sample","scene","narrow","verify","look"):
            self.assertEqual(len({r[key] for r in routes}),len(routes),key)
        for k in kits:
            self.assertEqual(len(k["routes"]),4)
            for r in k["routes"]:
                self.assertTrue(r["id"].startswith(k["id"]+"-"))
                self.assertIn(r["sample"],notes)
                self.assertIn(k["id"],records[r["sample"]]["kits"])
                self.assertTrue(r["cues"] and len(set(r["styles"]))==2)
                self.assertTrue(all(k["id"] in style_index[s]["fits"] for s in r["styles"]))

        for line in BRIEFS.splitlines():
            expected,q=line.split("|")
            args=SimpleNamespace(query=q,kit=None,route=None,style=None,variant=1,avoid=[])
            result=design.directions(args,kits,styles,db,notes)
            options=result["directions"]
            primary=options[0]["route"]
            self.assertIn(expected,(result["kit"]["id"],primary["id"]),q)
            self.assertEqual(len({x["route"]["id"] for x in options}),3,q)
            self.assertEqual(len({x["id"] for x in options}),3,q)
            self.assertTrue(all(result["kit"]["id"] in x["fits"] for x in options),q)
            refs=result["references"]
            self.assertEqual(refs[0]["id"],primary["sample"])
            self.assertTrue(all(r["why"] and r["analysis"] for r in refs),q)
            self.assertEqual(len({x["id"] for x in refs}),3,q)

    def test_alternatives(self):
        args=["plan","карта пунктов выдачи","--json"]
        picked=self.cli("design",*args)
        base=picked["directions"][0]
        omit=[base["id"],base["route"]["id"],picked["references"][0]["id"]]
        alt=self.cli("design",*args,"--avoid",omit[0],"--avoid",omit[1],"--avoid",omit[2].lower())
        self.assertEqual(set(omit),set(alt["excluded"]))
        for x in alt["directions"]:
            self.assertNotIn(x["id"],omit)
            self.assertNotIn(x["route"]["id"],omit)
            self.assertFalse(set(omit)&set(x["route"]["styles"]))
        for r in alt["references"]:
            self.assertNotIn(r["id"],omit)
        pinned=self.cli("design","plan","проект","--route","commerce-repeat","--style","gallery","--avoid","CP4311ECD3C","--json")
        self.assertEqual(pinned["kit"]["id"],"commerce")
        self.assertEqual(pinned["directions"][0]["route"]["id"],"commerce-repeat")
        self.assertNotIn("sample",pinned["directions"][0]["route"])
        self.assertEqual(pinned["directions"][0]["id"],"gallery")
        self.assertNotIn("CP4311ECD3C",[r["id"] for r in pinned["references"]])
        for pair in [("--avoid","missing"),("--route","missing"),("--route","map-points","--kit","brand"),
                     ("--style","atlas","--avoid","atlas"),("--route","map-path","--avoid","map-path")]:
            self.cli("design",*args,*pair,failure=True)

    def test_crop(self):
        args=["--subject",56,22,83,74,"--padding",14,"--json"]
        a,b=self.cli("crop","1600x1000","1280x600","390x540",*args)
        self.assertTrue(a["ok"])
        self.assertFalse(b["ok"] or b["art_direction"])
        self.assertAlmostEqual(b["suggested_position"][0],71.96624,places=4)
        fixed=self.cli("crop","1600x1000","390x540",*args,"--position",*b["suggested_position"])[0]
        self.assertTrue(fixed["ok"])
        conflict=self.cli("crop","1600x1000","390x540",*args,"--text",23,10,96,85)[0]
        self.assertTrue(conflict["text_conflict"] and conflict["art_direction"])
        self.assertIsNone(conflict["suggested_position"])
        portrait=self.cli("crop","800x1600","800x800","--subject",10,15,25,32,"--json")[0]
        self.assertEqual(portrait["suggested_position"],[50,30])
        for bad in [("0x10","1x2",*args),("10x10","20x20","--subject",0,10,100,5),
                    ("10x10","20x20",*args,"--text",0,0,50,"nan"),("1x1","2x2",*args,"--position",1,105)]:
            self.cli("crop",*bad,failure=True)

    def test_local_comparison(self):
        tool=(SKILL/"references/compare.html").read_text(encoding="utf-8")
        self.assertIn("default-src 'none'",tool)
        self.assertNotIn("https:",tool)
        self.assertIn("getImageData",tool)
        self.assertIn("compare.html",(SKILL/"references/figma.md").read_text(encoding="utf-8"))


    def test_atlas_completeness(self):
        db = self.db
        rows = db["references"]
        by_id = {x["id"]: x for x in rows}
        stats = self.cli("atlas", "stats")
        self.assertEqual(len(rows), 170)
        self.assertEqual(stats["references"], len(rows))
        self.assertEqual(len(by_id), len(rows))
        self.assertEqual(len(stats["sources"]), 8)
        for key, n in stats["sources"].items():
            self.assertEqual(sum(row["source"] == key for row in rows), n)
        for row in rows:
            for field in ("id", "source", "title", "category", "url", "transfer", "limit"):
                self.assertTrue(row[field].strip(), (row["id"], field))
        frames = {x["id"] for x in rows if x.get("imageUrl")}
        self.assertEqual(stats["visual"], 59)
        self.assertEqual(len(frames), stats["visual"])
        for code in frames:
            for key in ("style", "layout", "type", "palette", "mobileTest"):
                self.assertTrue(by_id[code][key].strip(), (code, key))
        ids = []
        for name, n in (("references", 170), ("pairs", 20), ("questions", 60),
                        ("dimensions", 24), ("tests", 14)):
            self.assertEqual(len(db[name]), n)
            ids.extend(item["id"] for item in db[name])
        self.assertEqual(len(set(ids)), len(ids))
        for pair in db["pairs"]:
            self.assertNotEqual(pair["left"], pair["right"])
            self.assertTrue({pair["left"], pair["right"]} <= frames)
        self.assertEqual(self.cli("atlas", "dimensions", "--json"), db["dimensions"])
        self.assertEqual(self.cli("atlas", "show", *by_id, "--json"), rows)

    def test_lookup_and_filters(self):
        mixed = self.cli("atlas", "show", "л04", "A01", "Т02", "w05", "--json")
        self.assertEqual([r["id"] for r in mixed], ["Л04", "А01", "T02", "W05"])
        self.assertIn("Диагнокат", self.cli("atlas", "show", "Л04", raw=True))
        examples = [
            ("лендинг кофейни", {"Л01", "В03"}),
            ("admin dashboard ticket queue", {"И01", "И03"}),
            ("панель отеля календарь бронирований", {"T04"}),
            ("inventory spreadsheet", {"И07"}),
        ]
        for query, expected in examples:
            with self.subTest(query=query):
                hits = self.search(query, "--limit", 5)
                self.assertTrue(0 < len(hits) <= 5)
                self.assertTrue(expected <= {r["id"] for r in hits})
                self.assertTrue(all(r["matched"] and r["score"] > 0 for r in hits))
                self.assertEqual(hits, sorted(hits, key=lambda r: -r["score"]))
        for source, query, expected in (("AWWwaRDS", "coffee", "Awwwards"),
                                        ("Лебедев", "кофе", "Студия Артемия Лебедева")):
            hits = self.search(query, "--source", source, "--visual", "--limit", 1)
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0]["source"], expected)
            self.assertTrue(hits[0]["imageUrl"])
        self.assertEqual(self.search("zzzzq983742"), [])
        self.assertEqual(self.search("таблица", "--source", "docs", "--visual"), [])

    def test_all_blind_briefs_and_review(self):
        tests = self.db["tests"]
        self.assertEqual(self.cli("studio", "list"), {x["id"]: x["product"] for x in tests})
        for task in tests:
            code = task["id"]
            with self.subTest(code=code):
                plain = self.cli("studio", "brief", code.lower(), raw=True)
                self.assertEqual(plain, task["brief"].strip())
                changed = self.cli("studio", "brief", code, "--change", raw=True)
                self.assertTrue(changed.startswith(plain))
                self.assertIn(task["change"], changed[len(plain):])
                for key in ("failure", "acceptance", "preserve"):
                    self.assertNotIn(task[key], changed)
                review = self.cli("studio", "review", code)
                self.assertEqual(review["task"], task)
                self.assertEqual(review["criteria"], self.db["reviewCriteria"])
                self.assertEqual(len(review["criteria"]), 6)

    def test_answers(self):
        pair = self.db["pairs"][0]
        selected = self.db["questions"][0]["options"][:2]
        payload = {"format": "smotr-answers-1", "answers": {
            "Q01": {"Выбор": selected, "Объяснение": "  важен контраст  "},
            "Q02": {"Объяснение": "  "}, pair["id"]: {"Впечатление": "Б", "Польза": "А"},
            "Л04": {"Оценка": "При условии"}, "D01": {"Выбор": ["Ход процесса"]},
            "E01": {"Успех основного сценария": "0"}, "Unknown": {"Выбор": "А"}}}
        path = self.write("мои ответы.json", payload)
        before = path.read_bytes()
        data = self.cli("studio", "answers", path)
        current = self.write("new.json", dict(payload, format="smotri-answers-1"))
        self.assertEqual(self.cli("studio", "answers", current), data)
        rows = {r["id"]: r for r in data["observations"]}
        self.assertEqual(set(rows), {"Q01", pair["id"], "Л04", "D01", "E01"})
        self.assertEqual(data["unknown_ids"], ["Unknown"])
        self.assertEqual(rows["Q01"]["answers"], {"Выбор": selected, "Объяснение": "важен контраст"})
        self.assertEqual(rows["E01"]["answers"]["Успех основного сценария"], "0")
        self.assertEqual(rows[pair["id"]]["options"]["А"]["id"], pair["left"])
        self.assertEqual(rows[pair["id"]]["options"]["Б"]["id"], pair["right"])
        only = self.cli("studio", "answers", path, "--only", "Q01")
        self.assertEqual(only["observations"], [rows["Q01"]])
        self.assertEqual(before, path.read_bytes())

    def test_journal(self):
        history = self.work / "история.jsonl"
        old = dict(project="Экспедиции", context="лендинг", entry="Озёра", object="карта",
                   structure="слои", action="сравнить", evidence="снимок", mobile="список")
        current = dict(old, project="Путеводитель", entry="  озера! ", action="выбрать", mobile="поиск")
        other = dict(current, project="Маршруты", entry="озера!", object="реестр", structure="строки")
        source = self.write("план.json", old)
        self.cli("studio", "compare", source, history, failure=True)
        self.assertFalse(history.exists())
        self.assertEqual(self.cli("studio", "record", source, history), {"added": True, "count": 1})
        first_bytes = history.read_bytes()
        self.assertEqual(self.cli("studio", "record", source, history), {"added": False, "count": 1})
        self.assertEqual(history.read_bytes(), first_bytes)
        self.assertTrue(self.cli("studio", "record", self.write("другой.json", other), history)["added"])
        before = history.read_bytes()
        result = self.cli("studio", "compare", self.write("новый.json", current), history)
        self.assertEqual(result["count"], 2)
        self.assertEqual([r["match_count"] for r in result["closest"]], [4, 4])
        self.assertEqual(result["closest"][0]["project"], old["project"])
        self.assertTrue(result["closest"][0]["inspect"])
        self.assertEqual(set(result["closest"][0]["same"]), {"entry", "object", "structure", "evidence"})
        weak = self.cli("studio", "compare", source, history)["closest"]
        self.assertEqual([r["match_count"] for r in weak], [6, 2])
        self.assertFalse(weak[1]["inspect"])
        self.assertEqual(history.read_bytes(), before)
        self.assertEqual([json.loads(line) for line in before.splitlines()], [old, other])
        link = self.work / "ссылка.jsonl"
        link.symlink_to(history)
        for path in (link, source, self.work / "wrong.txt"):
            self.cli("studio", "record", source, path, failure=True)
        self.assertEqual(history.read_bytes(), before)
        self.assertEqual(json.loads(source.read_text(encoding="utf-8")), old)

    def test_fail_closed(self):
        invalid = self.write("wrong.json", {"format": "bad", "answers": {}})
        bad_field = self.write("bad-field.json", {"format": "smotr-answers-1", "answers": {"Q01": ["А"]}})
        journal = self.work / "unsafe.jsonl"
        for script, cmd, *args in [
            ("atlas", "search", "кофе", "--limit", 0),
            ("atlas", "search", "coffee", "--limit", "NaN"),
            ("atlas", "show", "Л01", "Z999"),
            ("studio", "brief", "E00"), ("studio", "review", "E99"),
            ("studio", "answers", invalid), ("studio", "answers", bad_field),
            ("studio", "record", invalid, journal), ("studio", "compare", invalid, journal),
        ]:
            with self.subTest(cmd=cmd, args=args):
                self.cli(script, cmd, *args, failure=True)
        self.assertFalse(journal.exists())


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
