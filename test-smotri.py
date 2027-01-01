#!/usr/bin/env python3
"""Offline CLI regression tests. Run with python3 -B test-smotri.py [path/to/smotri-design]."""
import json
from collections import Counter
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
landing-result|сайт скилла для Codex, показываем бриф и результат
landing-program|Лендинг конференции, программа и выступления
landing-place|Restaurant website with opening hours
landing-lesson|Промостраница курса монтажа с пробным уроком
landing-edition|Промосайт весенней коллекции одежды
landing-cost|Сайт типографии с калькулятором печати
landing-type|Subscription landing page comparing monthly plans
landing-trial|Landing page with live demo
landing-trace|Сайт обжарщика кофе с историей производства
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
        for name in ("gallery.html","compare.html","movement.html"):
            self.assertNotRegex((SKILL/"references"/name).read_text(encoding="utf-8"),r"[\u2190-\u2199\u2794\u279c\u27a1]")
        self.assertIn("decorative-arrow",(SKILL/"scripts/probe.js").read_text(encoding="utf-8"))
        self.assertIn("без декоративных стрелок",self.cli("design","plan","сайт отеля","--json")["actions"])

    def test_draft_comparison(self):
        def sheet(name, areas, w=400):
            return dict(nodeId=name,width=w,height=800,roles=areas)
        def compare(*frames, failure=False):
            return self.cli("handoff","compare",self.write("layouts.json",dict(frames=frames)),failure=failure)
        # Two real 1440px covers, with different treatments of the same subject.
        cover=dict(subject=[645,106,760,660],copy=[60,521,460,96],action=[60,649,216,64])
        pair=[dict(nodeId=name,width=1440,height=900,roles=dict(cover,title=rect))
              for name,rect in [("A",[49,146,600,336]),("B",[52,135,590,351])]]
        self.assertEqual(compare(*pair)["comparisons"][0]["flag"],"same-layout")
        left=dict(title=[10,40,190,120],subject=[200,40,180,480],copy=[10,180,180,150],action=[10,365,115,56])
        poster=dict(title=[10,20,380,540],subject=[125,88,150,180],copy=[10,600,275,100],action=[260,730,130,50])
        a=sheet("1:1",left)
        b=sheet("1:2",dict(left,action=[15,460,115,56]))
        c=sheet("1:3",poster)
        d=sheet("1:4",{k:[400-x-w,y,w,h] for k,(x,y,w,h) in left.items()})
        r=compare(a,b,c,d,sheet("2:1",left,1440),sheet("2:2",poster,1440))
        self.assertFalse(r["canImplement"])
        self.assertEqual(len(r["comparisons"]),7)
        same,changed,mirror=[p for p in r["comparisons"] if p["nodes"][0]=="1:1"]
        self.assertEqual(same["flag"],"same-layout")
        self.assertEqual(set(same["coincident"]),{"title","subject","copy"})
        self.assertIsNone(changed["flag"])
        self.assertTrue(mirror["mirrored"])
        self.assertEqual(mirror["flag"],"same-layout")
        moved=sheet("3:1",{k:[x,y+64,w,h] for k,(x,y,w,h) in left.items()})
        shifted=compare(a,moved)["comparisons"][0]
        self.assertEqual(shifted["flag"],"same-layout")
        self.assertEqual(shifted["shift"],[0,-.08])
        # Exact threshold. Different directions prevent a common displacement.
        def threshold(off):
            frames=[sheet("4:"+str(i),{str(j):[500+(1-j)*i*off,j*100,200,100] for j in range(3)},1000)
                    for i in (0,1)]
            return compare(*frames)["comparisons"][0]
        self.assertEqual(threshold(50)["flag"],"same-layout")
        self.assertIsNone(threshold(51)["flag"])
        for bad in [a,dict(b,width=900),dict(b,height=False),dict(b,roles={}),dict(b,roles=dict(left,copy=[0,0,900,8])),
                    dict(b,roles=dict(left,copy=[1.0,4,-20,7])),dict(b,roles=dict(left,copy=[0,0,None,9])),
                    dict(b,roles=dict(left,copy=[0,10,True,10])),sheet("1:5",dict(x=[0,1,2,3],y=[1,2,3,4],z=[4,3,2,1]))]:
            compare(a,bad,failure=True)

    def test_actions_in_browser(self):
        # Optional integration test with the consumer's local Playwright. Never downloads a browser.
        import shutil
        if not shutil.which("node"):
            self.skipTest("Для браузерной проверки нужен Node.")
        test=r"""
const fs=require('node:fs'),assert=require('node:assert/strict')
const probe=fs.readFileSync(process.argv[1],'utf8')
let chromium
try { chromium=require('playwright').chromium } catch(e) { if(e.code==='MODULE_NOT_FOUND')process.exit(77);throw e }
const executablePath=process.env.SMOTRI_CHROMIUM || chromium.executablePath()
if(!fs.existsSync(executablePath))process.exit(77)
;(async()=>{
  const browser=await chromium.launch({headless:true,executablePath})
  try {
    const page=await browser.newPage()
    for(const width of [390,1440]) {
      await page.setViewportSize({width,height:900})
      const test=async (body,n)=>{
        await page.setContent('<style>button,.primary{display:inline-block;padding:16px;background:black;color:white;text-decoration:none}.plain{background:transparent;color:black;border:none;text-decoration:none}</style>'+body)
        const report=await page.evaluate(probe)
        assert.equal(report.counts['link-like-action']||0,n,body)
      }
      const main='<a class="primary" href="/install">Как установить</a>'
      await test(main+' <a href="/example">Смотреть пример</a>',1)
      await test(main+' <a class="plain" href="/example">Пример</a>',1)
      await test(main+'<span hidden>Ждите</span><a class="plain" href="/example">Пример</a>',1)
      await test('<button class="plain"><span style="border-bottom:1px solid">Продолжить</span></button>',1)
      await test('<button class="plain"><u>Создать</u></button>',1)
      const row='<button class="plain"><strong>Афиша</strong><span style="display:block">Фотография<br>и дата<br>выставки</span></button>'
      await test(row+row,0)
      await test(main+'<span style="display:contents">Дальше можно открыть </span><a class="plain" href="/example">пример</a>',0)
      await test('<p>Читайте <a href="/help">справку</a> по установке.</p>',0)
      await test('<nav><a href="/a">Пример</a> <a href="/b">Архив</a></nav>',0)
      await test('<div role="tablist"><button role="tab"><u>Сейчас</u></button></div>',0)
      const choice='<div role="group" aria-label="Обложка"><button class="plain" aria-pressed="true">Плакат</button>'
      const other='<button class="plain" aria-pressed="false">Коллаж</button>'
      await test(choice+other+'</div>',0)
      await test(choice+other.replace('Коллаж','<u>Коллаж</u>')+'</div>',1)
      await test(choice+main+'</div>',1)
      await test('<div role="group" aria-label="Команды">'+main+'<a class="plain" href="/demo">Пример</a></div>',1)
      await test(main+' <button class="plain" style="border:2px solid">Отмена</button>',0)
    }
  } finally { await browser.close() }
})().catch(e=>{console.error(e);process.exitCode=1})
"""
        result=subprocess.run(["node","-e",test,str(SKILL/"scripts/probe.js")],
                              cwd=SKILL.parent.parent,text=True,capture_output=True,timeout=45)
        if result.returncode==77:
            self.skipTest("Нет локального Playwright с Chromium.")
        self.assertEqual(result.returncode,0,result.stderr)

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

    @staticmethod
    def motion():
        spec = importlib.util.spec_from_file_location("smotri_motion", SKILL / "scripts/motion.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_motion_library(self):
        data = self.motion().data()
        stats = self.cli("motion", "stats")
        self.assertEqual(stats, data["summary"])
        items = data["items"]
        ids = {r["id"]:r for r in items}
        self.assertEqual(len(ids), len(items))
        self.assertEqual(len(items), stats["records"])
        urls = [url for r in items for url in r["urls"].values()]
        self.assertEqual(len(set(urls)), len(urls))
        self.assertEqual(len(urls), stats["links"])
        self.assertTrue(all(url.startswith("https://") for url in urls))
        self.assertEqual(Counter(r["source"] for r in items), stats["source"])
        self.assertEqual(Counter(k for r in items for k in r["urls"]), stats["links_by_stack"])
        families = Counter(r.get("family",r["id"]) for r in items)
        self.assertEqual(len(families), stats["groups"])
        self.assertEqual(sum(n>1 for n in families.values()), stats["multistack"])
        reviewed = [r for r in items if "study" in r]
        self.assertGreaterEqual(len(reviewed), 1321)
        self.assertEqual(len(reviewed), stats["studies"])
        self.assertEqual(Counter(r["sample"]["stack"] for r in reviewed), stats["reviewed_stack"])
        self.assertEqual(Counter(r["sample"]["method"] for r in reviewed), stats["method"])
        self.assertEqual(Counter(r["source"] for r in reviewed), stats["reviewed_source"])
        self.assertEqual(sum(len(r["sample"]["times"]) for r in reviewed), stats["frames"])
        for key in ("seen","mind","transfer","test"):
            self.assertEqual(len({r["study"][key] for r in reviewed}), len(reviewed), key)
        for r in items:
            if "study" not in r:
                self.assertTrue(r["boundary"])
                self.assertNotIn("sample",r)
                continue
            sample=r["sample"]
            self.assertIn(sample["stack"],r["urls"])
            self.assertIn(r["topic"],data["topics"])
            self.assertEqual(len(sample["times"]),7,r["id"])
            self.assertEqual(sorted(set(sample["times"])),sample["times"],r["id"])
            self.assertGreaterEqual(sample["times"][0],0)
            if sample["method"]=="clip":
                self.assertLessEqual(sample["times"][-1],sample["span"]+0.05)
                self.assertGreaterEqual(sample["duration"]+0.05,sample["span"])
            else:
                self.assertIn(sample["browser"],("Chromium","WebKit"))
                self.assertEqual(len(sample["size"]),2)
            for stack,target in r.get("versions",{}).items():
                self.assertIn(stack,ids[target]["urls"])
                self.assertEqual(ids[target]["family"],r["family"])
                self.assertEqual(ids[target]["versions"],r["versions"])

    def test_motion_sources(self):
        d = self.motion().data()
        lessons = d["lessons"]
        self.assertGreaterEqual(len(lessons),148)
        self.assertEqual(d["summary"]["lessons"],len(lessons))
        self.assertEqual(len({r["url"] for r in lessons}),len(lessons))
        self.assertEqual(Counter(r["series"] for r in lessons),d["summary"]["lesson_series"])
        for r in lessons:
            self.assertIn(r["topic"],d["topics"])
            self.assertTrue(r["url"].startswith("https://"))
            self.assertTrue(all(r[k] for k in ("mechanism","adapt","test","stack")))
            self.assertIsInstance(r["tools"],list)
            if not r["tools"]:
                self.assertEqual(r["series"],"Принципы")
        hits = self.cli("motion","read","GSAP","--stack","react","--limit",2,"--json")
        self.assertTrue(hits)
        self.assertTrue(all("react" in r["stack"] for r in hits))
        self.assertEqual([hits[0]],self.cli("motion","show",hits[0]["id"].lower(),"--json"))

    def test_motion_routes(self):
        m = self.motion()
        d = m.data()
        kits = json.loads((SKILL/"references/kits.json").read_text(encoding="utf-8"))
        routes = self.cli("motion","routes","--json")
        self.assertEqual(set(routes),{r["id"] for kit in kits for r in kit["routes"]})
        self.assertEqual(len(routes),d["summary"]["routes"])
        topics = self.cli("motion","topics","--json")
        self.assertEqual(set(topics),set(d["topics"]))
        self.assertEqual(len(topics),d["summary"]["topics"])
        self.assertEqual(len(topics),20)
        for v in d["topics"].values():
            self.assertEqual(len(v["layouts"]),4)
            self.assertEqual(len({x["scene"] for x in v["layouts"]}),4)
            self.assertTrue(all(x["name"] and x["narrow"] for x in v["layouts"]))
        for k,route in d["routes"].items():
            with self.subTest(route=k):
                self.assertEqual(route["title"],routes[k])
                g=m.plan("Экранная демонстрация с анимацией",route=k,pinned=True)
                self.assertEqual(g["route"],k)
                self.assertEqual(g["topic"],route["topic"])
                self.assertEqual(g["sequence"],route["sequence"])
                quiet=m.plan("Экранная демонстрация с анимацией",route=k,pinned=True,reduced=True)
                self.assertEqual(quiet["mode"],"static")
                self.assertEqual(quiet["reduced"],route["reduced"])
                self.assertFalse(quiet.get("sequence") or quiet.get("examples"))
        for kit in ("print","object","packaging","signage","email"):
            self.assertIsNone(m.plan("Печатный плакат выставки",kit))
        self.assertEqual(m.plan("печатный плакат")["mode"],"static")

    def test_motion_actions(self):
        m=self.motion()
        actions=self.cli("motion","actions","--json")
        self.assertEqual(len(actions),m.data()["summary"]["actions"])
        self.assertEqual(set(actions),set(m.ACTION_PATTERNS))
        self.assertGreaterEqual(len(actions),66)
        for k,guide in m.data()["actions"].items():
            with self.subTest(action=k):
                self.assertTrue(guide["refs"])
                for ref in guide["refs"]:
                    self.assertTrue(m.catalog()[ref]["study"])
                g=m.plan("",action=k)
                self.assertEqual(g["action"],k)
                self.assertEqual(g["topic"],guide["topic"])
                self.assertEqual(g["name"],actions[k])
                self.assertTrue(all(g[f] for f in ("anchor","sequence","alternative","interrupt","reduced","test","examples")))
                self.assertTrue(all(ex["id"] in guide["refs"] for ex in g["examples"]))
                quiet=m.plan("",action=k,reduced=True)
                self.assertEqual(quiet["mode"],"static")
                self.assertNotIn("examples",quiet)
                self.assertNotIn("sequence",quiet)
        g=self.cli("motion","plan","--action","copy","--stack","react","--json")
        self.assertEqual([e["id"]for e in g["examples"]],["MO003"])
        blocked=self.cli("motion","plan","--action","copy","--stack","vue","--avoid","mo003","--json")
        self.assertFalse(blocked["examples"])
        self.assertIn("boundary",blocked)

    def test_motion_intent(self):
        m=self.motion()
        lines="""tabs|switch|svelte|На Svelte переход между вкладками, без React и без прокрутки
route|vector|vue|Веб-карта на Vue, анимировать маршрут до точки, без движения камеры
active-nav|switch|react|React. Подсветка текущего пункта навигации без выезжающего меню
cart|feedback|react|Добавить товар в корзину без перелёта фото. React
save|feedback|web|Микроанимация сохранения формы без спиннера и без тряски, только HTML и CSS
upload|loading|js|JS wait for actual file upload progress, avoid infinite spinners
copy|feedback|react|React microinteraction, confirm copying a link to clipboard only after success
shared|page|vue|Vue маршрут между страницами с общей фотографией, без галереи
carousel|gallery|react|React no animation, static alternative to a carousel for users with reduced motion
loader|loading|react|Загрузка отчёта в React, индикатор прогресса, без анимации
reorder|drag|js|Vanilla JS only, no React. Reorder list items by drag and drop
compare|drag|react|React drag a slider to compare before and after restoration photos
archive|drag|react|React Native, свайп строки в списке писем для архивации
scrub|media|react|React аудиоплеер, перетаскивание позиции воспроизведения по дорожке"""
        for line in lines.splitlines():
            action,topic,stack,q=line.split("|")
            with self.subTest(q=q):
                g=m.plan(q)
                self.assertEqual((g.get("action"),g["topic"],g["stack"]),(action,topic,stack))
                self.assertTrue(all(e["requested_stack"]==stack for e in g.get("examples",[])))
                if action in ("carousel","loader"):
                    self.assertEqual(g["mode"],"static")
                    self.assertNotIn("examples",g)
                if action=="archive":self.assertIn("React Native",g["scope"])
                if action=="tabs":
                    self.assertIn("без прокрутки",g["omit"])
                    self.assertFalse(any("scroll" in x["title"].lower() for x in g["examples"]))
                if action=="save":self.assertEqual(len(g["omit"]),2)
                if action=="cart":self.assertEqual(m.kit_for(q),"commerce")
                if action=="route":self.assertEqual(m.kit_for(q),"map")
        self.assertEqual(m.infer("Кинетическая типографика"),"type")
        self.assertEqual(m.infer("Переключение списка и сетки"),"switch")

    def test_motion_static_layouts(self):
        q="React no animation, static alternative to a carousel for users with reduced motion"
        g=self.cli("design","plan",q,"--json")
        self.assertEqual(g["motion"]["mode"],"static")
        self.assertEqual({o["route"]["id"] for o in g["directions"]},
                         {"view-carousel-1","view-carousel-2","view-carousel-3"})
        for option in g["directions"]:
            self.assertEqual(option["motion"],g["motion"]["reduced"])
            self.assertNotIn("sample",option["route"])
            self.assertNotEqual(option["id"],"kinetic")
        other=self.cli("design","plan",q,"--avoid","gallery","--variant",2,"--json")
        self.assertTrue(all(o["id"]!="gallery" for o in other["directions"]))
        pinned=self.cli("design","plan","проект","--route","motion-title","--reduced","--json")
        self.assertEqual(pinned["directions"][0]["route"]["scene"],pinned["motion"]["reduced"])

    def test_motion_layouts(self):
        m = self.motion()
        groups = {**m.data()["actions"],**m.data()["topics"]}
        index = m.layouts()
        self.assertEqual(len(index),m.data()["summary"]["layouts"])
        self.assertEqual(len(index),len(groups)*4)
        self.assertGreaterEqual(len(index),344)
        for field in ("id","scene","narrow"):
            self.assertEqual(len({r[field]for r in index.values()}),len(index))
        for key, guide in groups.items():
            layouts=guide["layouts"]
            self.assertEqual(len(layouts),4)
            self.assertEqual(len({r["name"]for r in layouts}),4)
            for r in layouts:
                self.assertTrue(r["id"].startswith("view-"+key+"-"))
                g=m.plan("React",route=r["id"],pinned=True,reduced=True)
                self.assertEqual(g["layouts"][0],r)
                self.assertEqual(g["topic"],index[r["id"]]["topic"])
                self.assertEqual(g.get("action"),index[r["id"]]["action"])
                self.assertEqual(g["mode"],"static")
        rows=self.cli("motion","layouts","--action","copy","--json")
        self.assertEqual([r["id"]for r in rows],["view-copy-"+str(i)for i in range(1,5)])
        for script in ("motion","design"):
            args=("plan","Раскрытие FAQ на React","--route","view-accordion-3","--avoid","view-accordion-1")
            g=self.cli(script,*args,"--json")
            layouts=[o["route"] for o in g["directions"]] if script=="design" else g["layouts"]
            self.assertEqual(len(layouts),3)
            self.assertEqual(layouts[0]["id"],"view-accordion-3")
            self.assertNotIn("view-accordion-1",[r["id"] for r in layouts])
            self.cli(script,*args,"--avoid","view-accordion-3",failure=True)
        styles=json.loads((SKILL/"references/styles.json").read_text(encoding="utf-8"))
        for k in ("material","type","avoid"):
            self.assertEqual(len({s["control"][k] for s in styles}),len(styles))
        for option in g["directions"]:
            self.assertEqual(option["material"],option["control"]["material"])
            self.assertEqual(option["type"],option["control"]["type"])

    def test_action_frames(self):
        m=self.motion()
        images=json.loads((SKILL/"references/screens.json").read_text(encoding="utf-8"))
        works=json.loads((SKILL/"references/collection.json").read_text(encoding="utf-8"))
        works={w["id"]:w for w in works["works"]}
        used=set()
        questions=set()
        for k,r in m.data()["actions"].items():
            with self.subTest(action=k):
                s=r["still"]
                i=s["id"]
                self.assertNotIn(i,used)
                used.add(i)
                self.assertGreater(s["frame"],0)
                photo=images[i]["pictures"][s["frame"]-1]
                self.assertEqual(photo["file"],i+"-"+str(s["frame"])+".jpg")
                self.assertEqual(s["source"],works[i]["source"])
                self.assertEqual(s["url"],works[i]["url"])
                self.assertTrue(s["look"] and s["title"])
                self.assertTrue(r["question"].endswith("?"))
                self.assertNotIn(r["question"],questions)
                questions.add(r["question"])
                plan=m.plan("",action=k)
                self.assertEqual(plan["question"],r["question"])
                self.assertEqual(plan["still"]["look"],s["look"])
                self.assertNotIn("still",m.plan("",action=k,exclude=[i]))
        self.assertEqual(len(used),m.data()["summary"]["actions"])

    def test_react_examples_for_each_action(self):
        m=self.motion()
        unique=set()
        for action,guide in m.data()["actions"].items():
            with self.subTest(action=action):
                p=m.plan("",action=action,stack="react")
                study=guide["react_study"]
                ids=[e["id"]for e in p["examples"]]
                self.assertTrue(ids and study["look"])
                self.assertEqual(study["ids"],ids)
                self.assertEqual(p["look"],study["look"])
                self.assertLessEqual(set(ids),set(guide["refs"]))
                self.assertTrue(all(e["direct"] and e["observed_stack"]=="react" for e in p["examples"]))
                self.assertNotIn("look",m.plan("",action=action,stack="react",exclude=ids))
                self.assertNotIn("look",m.plan("",action=action,stack="react",reduced=True))
                unique.update(ids)
        self.assertGreaterEqual(len(unique),100)
        for stack,ids in [("js",["MO086","MO088"]),("react",["MO173","RB104"])]:
            g=m.plan("Смена материала на 3D модели",stack=stack)
            self.assertEqual([e["id"]for e in g["examples"]],ids)
            self.assertIn("look",g)
            partial=m.plan("Смена материала на 3D модели",stack=stack,exclude=ids[:1])
            self.assertNotIn("look",partial)
            self.assertEqual([e["id"]for e in partial["examples"]],ids[1:])
        rows=self.cli("motion","find","--source","docs","--direct","--json")
        self.assertEqual({r["id"]for r in rows},{"RD001","RD002"})

    def test_calendar_and_selected_finish(self):
        for text,action,work,ref in [
            ("Выбор даты в React","date","QS16F580E08","RA001"),
            ("DateRangePicker in React","date-range","CP912EFDF1C","RA002"),
            ("React. Выбор диапазона дат","date-range","CP912EFDF1C","RA002"),
            ("Переключение отделки кресла на React","swatch","AW575F946CB",None)
        ]:
            with self.subTest(text=text):
                result=self.cli("design","plan",text,"--json")
                move=result["motion"]
                self.assertEqual((move["action"],move["stack"]),(action,"react"))
                self.assertEqual(result["references"][0]["id"],work)
                self.assertEqual(move["still"]["id"],work)
                self.assertEqual(len({r["id"]for r in result["references"]}),3)
                self.assertTrue(result["directions"][0]["route"]["id"].startswith("view-"+action+"-"))
                if ref:self.assertEqual(move["examples"][0]["id"],ref)
        plain=self.cli("design","plan","Выбор даты","--json")
        self.assertEqual(plain["motion"]["action"],"date")
        self.assertEqual(self.motion().kit_for("Настенный календарь"),"print")
        self.assertEqual(self.motion().kit_for("React Hook Form, animate invalid email feedback"),"motion")
        self.assertIsNone(self.motion().action_for("Выбор датчика температуры"))
        model=self.motion().plan("Лендинг производителя светильников с 3D и переключением материала")
        self.assertEqual((model["action"],model["topic"]),("model","scene"))
        self.assertIn("текстуру",model["interrupt"])
        self.assertEqual(model["still"]["id"],"AW575F946CB")
        self.assertEqual(self.motion().action_for("Выбор материала без 3D"),"swatch")
        self.assertEqual(self.motion().action_for("React Three Fiber 3D material picker"),"model")
        rows=self.cli("motion","find","--source","aria","--stack","react","--direct","--json")
        self.assertEqual({r["id"]for r in rows},{"RA001","RA002"})
        result=self.cli("design","plan","Выбор даты в React","--avoid","qs16f580e08","--avoid","ra001","--json")
        self.assertNotIn("still",result["motion"])
        self.assertFalse(result["motion"]["examples"])
        self.assertNotIn("QS16F580E08",[r["id"]for r in result["references"]])
        plan=self.cli("motion","plan","--action","date-range","--avoid","cp912efdf1c","--json")
        self.assertNotIn("still",plan)
        screens=self.cli("design","find","Выбор даты","--screen","--limit","3","--json")
        self.assertIn("QS08BF63C53",{r["id"]for r in screens})
        # QS16F580E08 has a useful calendar only in its fragment, not in its screen.
        self.assertNotIn("QS16F580E08",{r["id"]for r in screens})
        fragments=self.cli("design","find","Выбор даты","--frame-type","fragment","--json")
        self.assertIn(("QS16F580E08",2),{(r["id"],r["match"]["number"]) for r in fragments})
        self.assertTrue(all("календар" in r["match"]["seen"].lower() for r in screens))
        self.assertTrue(all(any("календар" in p["seen"].lower() for p in r["extra"]["pictures"])for r in screens))

    def test_motion_scoped_constraints(self):
        m=self.motion()
        cases="""accordion|dialog|React, раскрытие ответа в FAQ, можно открыть несколько вопросов, высота текста разная
tabs|switch|React, при смене вкладок сохранить введённые в форму данные и фокус
scroll-progress|scroll|React. На длинной статье нужен индикатор прочитанного, сам текст не анимируй
shared|page|На Next.js анимировать переход из списка новостей в статью, общая обложка
load-more|layout|Next.js лента новостей, плавная подгрузка следующих статей по кнопке «Показать ещё»
promo|feedback|На Next.js микроанимация при проверке промокода, подсветить скидку только после ответа сервера
active-nav|switch|На Next.js при скролле меняй подсветку активного раздела в оглавлении статьи
contact-sheet|gallery|Сделай для React статичную версию карусели товаров, без анимаций, все фото рядом
-|scroll|Next.js, статичный первый экран без анимации, а ниже плавный вход блоков при прокрутке
quotes|gallery|На Next.js нужна карусель отзывов, переключение по точкам и свайпу без автопрокрутки
swatch|switch|Next, плавная смена фотографий товара при выборе оттенка с сохранением ракурса
shared|page|переход из списка в карточку товара на React
dropzone|drag|Перенос файлов с диска в React"""
        for line in cases.splitlines():
            action,topic,q=line.split("|")
            with self.subTest(q=q):
                for response in (m.plan(q),self.cli("design","plan",q,"--json")["motion"]):
                    self.assertEqual((response.get("action","-"),response["topic"],response["stack"]),(action,topic,"react"))
                    self.assertEqual(response["mode"],"static" if action=="contact-sheet" else "prototype")
                    if action=="scroll-progress":self.assertIn("текст без анимации",response["omit"])
                    if action=="-":self.assertIn("первый экран без анимации",response["omit"])
                    if action=="quotes":
                        self.assertIn("без автопрокрутки",response["omit"])
                        self.assertIn("автор",response["sequence"])
                    if action=="contact-sheet":self.assertIn("все фотографии рядом",response["reduced"])
                    if action=="shared":self.assertIn("обложк",response["sequence"])
        self.assertEqual(m.plan("React. Индикатор чтения статьи, без анимации",reduced=True)["mode"],"static")
        self.assertEqual(m.plan("Next.js. Статичный первый экран без анимации, ниже движение при прокрутке",
                                reduced=True)["mode"],"static")

    def test_motion_payment(self):
        m=self.motion()
        for q in ("Оплата отклонена. Покажи анимацию успеха в React",
                  "Stripe webhook is delayed. Animate the order confirmation screen while we wait for the capture result",
                  "Вывод средств. После таймаута анимация кнопки повторной попытки",
                  "Возврат по карте в обработке. Праздничная анимация галочки"):
            g=m.plan(q)
            self.assertIn("финального статуса",g["constraint"],q)
            self.assertFalse(g.get("examples"),q)
            self.assertFalse(g.get("action"),q)
        self.assertNotIn("финального статуса",m.plan("Перевод текста. React tabs")["constraint"])

    def test_motion_filters_and_variants(self):
        m=self.motion()
        shared = self.cli("motion","find","Magnetic filings","--exact","--stack","vue","--json")
        self.assertEqual(len(shared),1)
        self.assertEqual(shared[0]["id"],"MO178")
        self.assertEqual(shared[0]["observed_stack"],"react")
        self.assertFalse(shared[0]["direct"])
        self.assertFalse(m.find("MO178",stack="vue",direct=True,literal=True))
        self.assertFalse(m.find("MO072",literal=True))
        self.assertTrue(m.find("MO072",links=True,literal=True)[0]["boundary"])
        self.assertEqual(m.find("MV003",stack="vue",direct=True,literal=True)[0]["id"],"MV003")
        self.assertFalse(m.find("MV003",exclude=["MO003"],literal=True))
        first,second=[m.find("",topic="gallery",stack="react",variant=i,limit=5) for i in (1,2)]
        self.assertNotEqual(first[0]["id"],second[0]["id"])
        self.assertTrue(all(x["direct"] and x["topic"]=="gallery" for x in first+second))
        all_hits=m.find("",topic="scroll",limit=60)
        self.assertEqual(len({x.get("family",x["id"]) for x in all_hits}),len(all_hits))
        for cmd in (("plan","--route","bad"),("plan","--action","unknown"),("plan","--variant",10),
                    ("plan","--action","copy","--topic","gallery"),("plan","--action","copy","--route","motion-title"),
                    ("find","--exact"),("show","BAD"),("find","--avoid","BAD"),("find","--direct","--links"),
                    ("find","--limit",0),("read","--limit",101)):
            self.cli("motion",*cmd,failure=True)

    def test_motion_album(self):
        out=self.work/"motion gallery.html"
        self.cli("motion","album",out,raw=True)
        text=out.read_text(encoding="utf-8")
        self.assertNotIn('src="library-motion.js"',text)
        self.assertIn('script-src \'unsafe-inline\'',text)
        self.assertIn("connect-src 'none'",text)
        self.assertIn("window.SMOTRI_MOTION=",text)
        content=text.split("window.SMOTRI_MOTION=",1)[1].split(";</script>",1)[0]
        self.assertNotIn("<",content)
        data=json.loads(content)
        self.assertEqual(data,self.motion().data())
        self.assertNotIn("local",data)
        self.cli("motion","album",out,failure=True)
        self.assertEqual(out.read_text(encoding="utf-8"),text)
        self.cli("motion","album",self.work/"a.txt",failure=True)

    def test_motion_handoff(self):
        track=dict(trigger="Открыть",anchor="Заголовок",change="Высота",interrupt="Свернуть",
                   reduced="Показать текст сразу",durationMs=200)
        meta=dict(fileKey="Sample",version="34",scope="FAQ",behavior="Вопрос и ответ",
                  frames=[dict(nodeId="1:2",width=390,state="Вопрос"),dict(nodeId="1:3",width=390,state="Ответ")])
        track.update({"from":"1:2","to":"1:3"})
        path=self.write("review.json",dict(meta,motion=[track]))
        value=self.cli("handoff","review",path)
        self.assertEqual(value["motion"],[track])
        decision=self.write("choice.json",dict(decision="approved",digest=value["digest"],by="fixture",source="unit test"))
        self.assertTrue(self.cli("handoff","check",path,decision)["canImplement"])
        for change in (dict(durationMs=220),dict(interrupt="Отменить"),dict(reduced="Неподвижная панель")):
            changed=self.write("changed.json",dict(meta,motion=[dict(track,**change)]))
            proc=subprocess.run([sys.executable,"-B",str(SKILL/"scripts/handoff.py"),"check",changed,decision],
                                capture_output=True,text=True,timeout=10)
            self.assertEqual(proc.returncode,1)
            self.assertEqual(json.loads(proc.stdout)["state"],"changed")
        driver=dict(track,driver="Позиция пальца")
        del driver["durationMs"]
        self.assertFalse(self.cli("handoff","review",self.write("gesture.json",dict(meta,motion=[driver])))["canImplement"])
        for wrong in (dict(track,durationMs=True),dict(track,durationMs=-1),dict(track,to="1:4"),
                      dict(track,driver="time"),dict(track,reduced=""),dict(driver,driver=""),None):
            self.cli("handoff","review",self.write("bad.json",dict(meta,motion=[wrong])),failure=True)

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
        self.assertEqual(len(routes),126)
        for key in ("id","sample","scene","narrow","verify","look"):
            self.assertEqual(len({r[key] for r in routes}),len(routes),key)
        for k in kits:
            self.assertEqual(len(k["routes"]),10 if k["id"]=="landing" else 4)
            for r in k["routes"]:
                self.assertTrue(r["id"].startswith(k["id"]+"-"))
                if k["id"]=="landing":
                    self.assertEqual(len(r["alternatives"]),3)
                    for other,values in r["alternatives"].items():
                        self.assertNotEqual(other,r["id"])
                        self.assertIn(other,{x["id"] for x in k["routes"]})
                        self.assertEqual(set(values),{"name","when","scene","narrow","verify"})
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

    def test_web_brief_scope(self):
        for q,key in [
            ("Печатная программа фестиваля, буклет со временем сеансов","print"),
            ("One-page invoice PDF for print","print"),
            ("Анимация печатного плаката на сайте","landing"),
            ("Оплата без доставки и промокода","checkout"),
            ("Сайт авиакомпании с бронированием","service"),
            ("Сайт с картой пунктов выдачи","map"),
            ("Сайт с формой оплаты","checkout"),
            ("Логотип для сайта кофейни","brand"),
            ("Кнопка копирования ссылки на лендинг в React","motion"),
            ("Возврат со страницы оплаты. Платёж ещё проверяется","checkout"),
            ("Возврат средств по карте в обработке","finance"),
        ]:
            result=self.cli("design","plan",q,"--json")
            self.assertEqual(result["kit"]["id"],key,q)
            if key in ("finance","checkout"):
                self.assertIn("финального статуса",result["motion"]["constraint"])
        for opt in ([],["--reduced"],["--variant","2"],["--avoid","landing-cut"]):
            result=self.cli("design","plan","Сайт кофейни без тарифов и калькулятора",*opt,"--json")
            routes=[d["route"] for d in result["directions"]]
            self.assertEqual(routes[0]["id"],"landing-place")
            self.assertTrue(all("alternatives" not in r for r in routes))
            self.assertFalse({"landing-type","landing-cost","landing-trial"} & {r["id"] for r in routes})
            self.assertNotIn("проб",str([r["scene"] for r in routes]))
            if "--reduced" in opt:self.assertEqual(result["motion"]["mode"],"static")
        one=self.cli("design","plan","сайт","--route","landing-type","--json")
        self.assertEqual(one["directions"][0]["route"]["id"],"landing-type")
        for opt in (["--avoid","landing-place"],["--route","landing-trace"]):
            cafe=self.cli("design","plan","лендинг кафе",*opt,"--json")
            self.assertTrue(cafe["directions"][0]["route"].get("adapted"))
            self.assertNotIn("дверц",cafe["motion"]["sequence"])
        for text,opt in (("нового отеля",[]),("бара с адресом и телефоном",["--reduced"])):
            move=self.cli("design","plan","Лендинг "+text,*opt,"--json")["motion"]
            self.assertEqual(move["route"],"landing-place")
            self.assertIn("вход",move["reduced"].lower())
            for field in ("anchor","sequence","reduced","test"):
                self.assertNotIn("кофейн",move.get(field,"").lower(),field)
        variants=[self.cli("design","plan","Сайт мастерской","--style","cinema","--variant",n,"--json")
                  for n in (1,2)]
        self.assertNotEqual(*[[item["route"]["id"] for item in v["directions"]] for v in variants])
        for text in ("без сравнения тарифов","без платной подписки","без демо и макро",
                     "без подписок и платных тарифов","без списка тарифов","без годовой подписки",
                     "без блока сравнения тарифов","без платных тарифов и годовой подписки"):
            r=self.cli("design","plan","Лендинг "+text,"--json")
            self.assertNotIn("landing-type",[x["route"]["id"] for x in r["directions"]],text)
        for text in ("без иллюстраций, с годовой подпиской","без комиссии, тарифы для команд"):
            r=self.cli("design","plan","Лендинг "+text,"--json")
            self.assertEqual(r["directions"][0]["route"]["id"],"landing-type",text)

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
