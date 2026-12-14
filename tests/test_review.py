import csv
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from review import (ROOT, DATA, NOTICE, FIELDS, catalog, read_csv, find, number, check,
                    render, review, main)
from validate_cases import evaluate


class TestChecks(unittest.TestCase):
    def setUp(self):
        self.s=catalog()
        self.b=read_csv(ROOT/"examples/budget.csv")[0]
        self.c=read_csv(ROOT/"examples/settlement.csv")[0]

    def bcheck(self,**kw):
        return check(dict(self.b,**kw),"budget",self.s)

    def scheck(self,**kw):
        return check(dict(self.c,**kw),"settlement",self.s)

    def test_ministry_sample(self):
        self.assertEqual(self.bcheck()["derived"],{"증감액":"360393","증감률(%)":"18.9"})

    def test_negative(self):
        for sign in ("-","△","▲","−"):
            self.assertEqual(number(sign+"1,200"),-1200)

    def test_invalid(self):
        for s in ("1,20","NaN","100%","--1","1e4","백만원","=2+3"):
            with self.assertRaises(ValueError):
                number(s)

    def test_zero(self):
        r=self.bcheck(base="0",proposal="30",change="30",rate="-")
        self.assertNotIn("증감률(%)",r["derived"])
        self.assertEqual(r["status"],"보류")

    def test_rate_precision(self):
        self.assertEqual(self.bcheck(base="80",proposal="79",change="-1",rate="-1.3")["status"],"산술 일치")

    def test_unresolved(self):
        r=self.scheck()
        self.assertEqual(r["status"],"보류")
        self.assertNotIn("잔차",r["derived"])
        self.assertEqual(r["derived"]["집행률(%)"],"100.0")

    def test_zero_carry(self):
        self.assertEqual(self.scheck(carry="0",unused="0")["status"],"산술 일치")

    def test_mismatch_and_missing(self):
        r=self.scheck(spent="9999")
        self.assertEqual(r["status"],"재확인")
        self.assertTrue(r["unresolved"])

    def test_source(self):
        for args in [dict(source="S25-1"),dict(source="unregistered"),dict(page="0"),
                     dict(unit="USD"),dict(proposal="-1"),dict(ministry="")]:
            with self.assertRaises(ValueError):
                self.bcheck(**args)

    def test_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"a.csv"
            for text in ("","a,a\n1,2","a,b\n1","a\n1,2"):
                p.write_text(text)
                with self.assertRaises(ValueError):
                    read_csv(p)
            lines=(ROOT/"examples/budget.csv").read_text().splitlines()
            p.write_text("\n".join([lines[0],lines[1],lines[1]]))
            with self.assertRaises(ValueError):
                review(p,"budget")

    def test_cli(self):
        with redirect_stderr(StringIO()),redirect_stdout(StringIO()) as output:
            self.assertEqual(main(["budget",str(ROOT/"examples/budget.csv"),"--strict","--json"]),1)
            self.assertIn(NOTICE,output.getvalue())
            with self.assertRaises(SystemExit) as ctx:
                main(["settlement",str(ROOT/"examples/budget.csv")])
            self.assertEqual(ctx.exception.code,2)


class TestCoverage(unittest.TestCase):
    def test_index(self):
        rows=read_csv(DATA/"cases.csv")
        self.assertEqual(len(rows),1003)
        self.assertEqual(len({(r["source"],r["page"]) for r in rows}),1003)
        self.assertEqual(len({r["ministry"] for r in rows}),60)
        self.assertEqual({r["source"] for r in rows},{r["source"] for r in read_csv(DATA/"editions.csv")})

    def test_sector(self):
        x=find("개인 기초연구","과학기술정보통신부",stage="budget",year="2026")
        self.assertEqual(x["items"][0]["page"],"314")
        self.assertEqual(find("연구",ministry="존재하지않는기관")["total"],0)

    def test_years(self):
        for y in range(2022,2027):
            self.assertGreater(find(year=str(y))["total"],0)
        self.assertEqual(len(find("국제기구 사업분담금",ministry="외교부")["items"])>=3,True)

    def test_ministries(self):
        now={r["ministry"] for r in read_csv(DATA/"ministry.csv")}-{"기획재정부","기획예산처"}
        self.assertEqual(len(now),19)
        for stage in FIELDS:
            items=review(ROOT/"examples"/(stage+".csv"),stage)
            self.assertEqual(len(items),19)
            self.assertEqual({r["input"]["ministry"] for r in items} - {"기획재정부"},now-{"재정경제부"})
            self.assertTrue(all(r["section"] for r in items))
            self.assertIn(NOTICE,render(items))

    def test_regenerate(self):
        self.assertEqual((ROOT/"docs/results.md").read_text().strip(),evaluate().strip())

    def test_notices(self):
        for p in [ROOT/"README.md",*ROOT.glob("agents/*.md"),*ROOT.glob("skills/*/SKILL.md")]:
            self.assertIn(NOTICE,p.read_text())
