"""Release 3. Exercise the public CLI, including all filters and the actual frame match."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SCRIPTS=Path(__file__).resolve().parent / "skills/smotri-design/scripts"
sys.path.insert(0,str(SCRIPTS))
import copycheck
import research


class Intake(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.work=Path(t.name)

    def run_cli(self,*args,bad=False):
        p=subprocess.run([sys.executable,"-B",str(SCRIPTS/"design.py"),*map(str,args),"--json"],
                         text=True,capture_output=True,timeout=30,cwd=self.work)
        self.assertNotIn("Traceback",p.stderr)
        self.assertEqual(p.returncode,2 if bad else 0,p.stderr)
        if not bad:return json.loads(p.stdout)

    def structured(self,doc,*flags,bad=False):
        path=self.work/"task.json"
        path.write_text(json.dumps(doc),encoding="utf-8")
        return self.run_cli("plan","--brief",path,*flags,bad=bad)

    def test_intent(self):
        for q,k in [("Не нужен логотип, сделай сайт мастерской","landing"),
                     ("Сделай сайт мастерской, логотип уже есть","landing"),
                     ("Сайт с формой заявки без оплаты","landing"),
                     ("Сделай логотип для сайта мастерской","brand"),
                     ("Проверь отказ оплаты","checkout"),("Сайт без каталога","landing")]:
            v=self.run_cli("plan",q,"--compact","--explain")
            self.assertEqual(v["kit"],k,q)
            self.assertIn("alternatives",v["explain"])
        r=self.run_cli("plan","Дашборд остатков без графиков, только таблица")
        self.assertNotEqual((r["motion"] or {}).get("action"),"chart")
        self.assertTrue(r["brief"]["avoid"])
        r=self.run_cli("plan","Лендинг. Проверь отказ оплаты.")
        self.assertEqual(r["kit"]["id"],"landing")
        self.assertEqual(r["brief"]["checks"],["Проверь отказ оплаты."])

    def test_structured(self):
        doc=dict(surface="storefront",actor="покупатель",goal="положить в корзину три синие чашки 350 мл",
                 action="cart",given=["две глазури"],avoid=["выдуманные фото товара"],
                 requires=["показать остаток"],motion=dict(mode="both",anchor="выбранная чашка"),
                 change="Осталось две чашки")
        r=self.structured(doc,"--route","commerce-rail")
        self.assertEqual(r["motion"]["action"],"cart")
        self.assertEqual(r["motion"]["anchor"],"выбранная чашка")
        self.assertEqual(r["brief"]["given"],doc["given"])
        self.assertEqual(r["brief"]["change"],doc["change"])
        self.assertEqual(self.structured(doc,"--compact")["kit"],"commerce")
        for arg in (dict(surface="404"),dict(motion=[]),dict(action="?",given="x"),
                    dict(requires=[3]),dict(typo="foo"),dict(action="cart",avoid=["cart"])):
            self.structured(dict(doc,**arg),bad=True)
        self.structured(doc,"--kit","brand",bad=True)
        self.run_cli("plan",bad=True)

    def test_frames(self):
        hits=self.run_cli("find","массовая правка","--evidence")
        self.assertNotIn("AW0B017D5B4",[x["id"] for x in hits["visible"]])
        self.assertIn("И07",[x["id"] for x in hits["documentation"]])
        err=self.run_cli("find","ошибка оплаты","--evidence")
        self.assertNotIn("LE4243",[x["id"] for x in err["visible"]])
        if not err["visible"]:self.assertTrue(err["gap"])
        for word,expected in (("корзина","LE4103"),("выбор даты","QS08BF63C53")):
            rows=self.run_cli("find",word,"--screen","--limit","3")
            self.assertIn(expected,[r["id"] for r in rows])
            for r in rows:
                pic=r["extra"]["pictures"][r["match"]["number"]-1]
                self.assertEqual(pic["seen"],r["match"]["seen"])
                self.assertEqual(pic["role"],"Экран или макет интерфейса")

    def test_research(self):
        src=self.work/"src.html"
        src.write_text('<style>css</style><main><h2>Карта</h2><p>Тариф на <b>двоих</b></p>'
                       '<nav>menu</nav><script>ignore()</script><p hidden>другое</p>'
                       '<p>Карта отключена.</p></main>',encoding="utf-8")
        res=research.scan(src,"тариф",2)
        self.assertEqual([v["quote"] for v in res["passages"]],["Тариф на двоих","Карта отключена."])
        self.assertTrue(res["passages"][1]["condition"])

    def test_relationships(self):
        for a,b in [("Доставка 500 ₽, сборка 800 ₽","Доставка 800 ₽, сборка 500 ₽"),
                    ("Оплата до 8 мая","Оплата от 8 мая"),("Карта не работает","Карта работает"),
                    ("Гость читает, редактор пишет","Редактор читает, гость пишет"),
                    ("Только онлайн","Онлайн"),("1 USDT","1 USD")]:
            self.assertTrue(list(copycheck.check([dict(before=a,after=b)])),a)
        self.assertFalse(list(copycheck.check([dict(before="Сборка 800 ₽, доставка 500 ₽",
                                                    after="Доставка 500 ₽, сборка 800 ₽")])))
if __name__=="__main__":unittest.main(verbosity=2)
