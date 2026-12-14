import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from evidence import extract, table, render, sections
from independent import packet, parse, reconcile
from holdout import verify, totals
from policy_compare import count
from review import NOTICE


REPORT = """## 1. 사업: 지연 방지 필요
### 가. 개요
(단위: 백만원)
<table>
<tr><th rowspan="2">지자체</th><th colspan="2">2024년</th></tr>
<tr><td>교부</td><td>이월</td></tr>
<tr><td>가</td><td>31,885</td><td>-</td></tr>
</table>
### 나. 검토의견
**계약 일정을 조정할 필요가 있음.**
2024년 3월 2일 계약. 2025년 1월 종료 예정.
| 대상 | 실집행 |
| --- | --- |
| 가 | 7 |
문의: 02-123-4567
지출 계획 보완이 필요함. (주: <table><tr><th>본예산 10</th></tr></table>)
## 2. 다른 항목
교부 933
"""


def section():
    return extract(REPORT,1,volume="V",page=4,subject="사업")


class ExtractionTests(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(next(sections(REPORT.splitlines()))[2], "1. 사업")
        data=section()
        self.assertEqual(data["source"]["last"],16)
        self.assertEqual([b["id"] for b in data["blocks"]],["L4","L11","L12"])
        self.assertIn("2024년 3월 2일",data["blocks"][1]["dates"])
        self.assertNotIn("933",render(data))
        self.assertNotIn("123-4567",render(data))
        self.assertNotIn("조정할 필요",render(data))
        self.assertIn(NOTICE,render(data))
        self.assertEqual(data["embedded"][0]["id"],"L16T1")
        self.assertIn("본예산 10",render(data))
        self.assertFalse(data["blocks"][1]["overview"])

    def test_merged_headers(self):
        grid=section()["blocks"][0]
        self.assertEqual(grid["rows"][1],["지자체","교부","이월"])
        self.assertEqual(grid["rows"][0][1:],["2024년","2024년"])
        self.assertEqual(grid["rows"][2][-1],"-")
        self.assertEqual(grid["unit"],"(단위: 백만원)")
        self.assertEqual(section()["blocks"][2]["rows"][-1],["가","7"])

    def test_reject_wrong_scope(self):
        for start,stop,subject in [(1,18,"사업"),(1,None,"다른 항목"),(0,None,"사업")]:
            with self.assertRaises(ValueError):
                extract(REPORT,start,volume="V",page=4,subject=subject,stop=stop)

    def test_table_errors(self):
        for content in ['<table><tr><td colspan="900000">x</td></tr></table>',
                        '<table><tr><td rowspan="2">x</td></tr></table>']:
            with self.assertRaises(ValueError):
                table([content])
        with self.assertRaises(ValueError):
            extract(REPORT.replace("</table>",""),1,volume="V",page=1,subject="사업")

    def test_text(self):
        x=extract("사업 집행액 0\n다른 자료 50",1,stop=1,volume="V",page=1,subject="사업")
        self.assertEqual(x["blocks"][0]["text"],"사업 집행액 0")


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.facts=[dict(case="A",ref=r,fact=t) for r,t in
                    [("L4","교부 31885"),("L11","계약기간 변경"),("L12","가 7")]]
        self.p=packet(section(),"A",self.facts)
        self.draft="## A\n- L4 | 교부 31,885 | 확인\n## B\n- L900 | 다른 사업 | 확인"
        self.other="## A\n- L11 | 변경 | 지급 31,885와 대조"

    def test_packet(self):
        self.assertNotIn("blocks",self.p)
        for ref in ("L10","L99","L4"):
            with self.assertRaises(ValueError):
                packet(section(),"A",self.facts+[dict(case="A",ref=ref,fact="추가")])

    def test_citation(self):
        for malformed in ("## A\n- L999 | 문제 | 조치","## B\n- L4 | 문제 | 조치",
                          "## A\n- L4 | 문제(L999) | 조치","## A\n- L4 | 문제 | "):
            with self.assertRaises(ValueError):
                parse(malformed,"A",set(self.p["facts"]))

    def test_independent(self):
        with self.assertRaises(ValueError):
            reconcile(self.p,self.draft,self.draft)
        result=reconcile(self.p,self.draft,self.other)
        self.assertEqual(result["review"][0]["new_refs"],["L11"])
        self.assertEqual(result["review"][0]["verify_numbers"]["31885"],["L4"])
        self.assertEqual(result["uncited"],["L12"])
        self.assertEqual(result["accepted"],[])

    def test_disposition(self):
        for marks in ({},{"A.1":("채택","사유")},{"A.1":("보완","")},{"A.2":("유보","사유")}):
            with self.assertRaises(ValueError):
                reconcile(self.p,self.draft,self.other,marks)
        result=reconcile(self.p,self.draft,self.other,{"A.1":("보완","계약 확인")})
        self.assertEqual(result["supplements"][0]["text"],"계약 확인")
        self.assertEqual(result["original"][0]["action"],"확인")

    def test_holdout(self):
        rows,coverage,verdicts=verify()
        self.assertEqual(count(rows,"base"),(29,0,7,22,0,0,12))
        self.assertEqual(count(rows,"full"),(29,9,14,6,0,1,12))
        self.assertEqual(count(rows,"reviewed"),(29,10,13,6,0,1,12))
        self.assertIn("전체 표 블록 46",totals(rows,coverage,verdicts))
        self.assertEqual(verdicts["보완"],8)
