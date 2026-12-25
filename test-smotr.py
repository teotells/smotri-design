#!/usr/bin/env python3
"""Offline CLI regression tests. Run with python3 -B test-smotr.py [path/to/smotr-design]."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

DEFAULT = Path(__file__).resolve().parent / "skills" / "smotr-design"
SKILL = Path(sys.argv[1]).expanduser().resolve() if len(sys.argv) > 1 else DEFAULT


class SmotrCLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = json.loads((SKILL / "references" / "atlas.json").read_text(encoding="utf-8"))

    def setUp(self):
        tmp = TemporaryDirectory(prefix="smotr cli ")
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
