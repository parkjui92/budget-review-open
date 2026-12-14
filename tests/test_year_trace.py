from pathlib import Path
import sys
from decimal import Decimal
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from year_trace import topics, read_csv, series,track,num,extract_amounts,run,DATA
from verify_panel import verify
from policy_compare import count


class TraceTests(unittest.TestCase):
    def setUp(self):
        self.rows=[dict(id=k,year=str(y),title="보증 연계",code="001",first="2",last="19",page="1")
                   for k,y in [("a",2022),("b",2023)]]
        self.issues=[dict(id=k,line="9",scope="가",issue=t) for k,t in
                     [("a","사업 지연과 이월"),("b","실집행 지연")]]
        self.link=[dict(earlier="a",later="b",reason="본문에서 연속성 확인")]

    def result(self,**kw):
        return track(series(self.rows),self.issues,{},**kw)

    def test_same_name_missing_code(self):
        self.rows[1]["code"]="002"
        self.assertFalse(self.result()["pairs"])
        self.assertEqual(len(self.result()["pending"]),1)
        self.assertEqual(self.result(links=self.link)["pairs"][0]["status"],"연속 후보")

    def test_same_code_new_title(self):
        self.rows[1]["title"]="다른 사업"
        self.assertEqual(len(self.result()["pending"]),1)
        self.assertFalse(self.result()["pairs"])

    def test_location_change(self):
        self.issues[0]["scope"]="나"
        self.assertEqual(self.result()["pairs"][0]["status"],"다른 대상의 유사 쟁점")

    def test_break_in_series(self):
        self.rows[1]["year"]="2025"
        pair=self.result()["pairs"][0]
        self.assertEqual(pair["status"],"비연속 재등장 후보")
        self.assertNotIn("next_year_gap",pair["changes"])

    def test_issue_missing(self):
        self.issues.pop()
        self.assertEqual(self.result()["pairs"][0]["status"],"자료 부족")

    def test_not_evidence_of_completion(self):
        a=dict(id="a",scope="가",line="4",status="계획",evidence="예정")
        self.assertEqual(self.result(actions=[a])["pairs"][0]["follow"][0]["assessment"],"이행 미확인")
        b=dict(a,id="b")
        self.assertIn("완료 미확인",self.result(actions=[a,b])["pairs"][0]["follow"][0]["assessment"])

    def test_metric_denominator(self):
        m=dict(id="a",line="5",scope="가",metric="취업",basis="수료자",unit="%",direction="상향",value="80")
        n=dict(m,id="b",basis="참여자",value="70")
        self.assertFalse(self.result(metrics=[m,n])["pairs"][0]["metrics"])
        n["basis"]="수료자"
        self.assertTrue(self.result(metrics=[m,n])["pairs"][0]["metrics"][0]["weakening"])

    def test_values(self):
        self.assertIsNone(num("-"))
        self.assertEqual(num("0"),Decimal(0))
        with self.assertRaises(ValueError):
            num("123,4567")
        self.issues[0]["line"]="20"
        with self.assertRaises(ValueError):
            self.result()

    def test_cannot_merge(self):
        self.rows.append(dict(self.rows[1],id="c",code="002"))
        with self.assertRaises(ValueError):
            self.result(links=[dict(self.link[0],later="c")])

    def test_ambiguous_footnote(self):
        text="""title
### 보증 연계(001)
(단위: 백만원)
<table>
<tr><td>사업명</td><td>2022년</td><td>2022년</td><td>2022년</td><td>2023년</td></tr>
<tr><td>사업명</td><td>예산액</td><td>예산현액</td><td>집행액</td><td>예산</td></tr>
<tr><td>사업명</td><td>본예산</td><td>예산현액</td><td>집행액</td><td>예산</td></tr>
<tr><td>가</td><td>7</td><td>7</td><td>7</td><td>15,8003) (주: 주석)</td></tr>
</table>"""
        r=dict(self.rows[0],last="9")
        self.assertEqual(extract_amounts(text,r)["following"],"-")
        self.assertEqual(extract_amounts(text,r,{"15,800"})["following"],"15800")

    def test_real_reports(self):
        scores,counts,result=verify()
        self.assertEqual(count(scores,"selected"),(20,7,10,3,0,0,8))
        self.assertEqual(counts,{"TP":9,"TN":7})
        nonzero=[p["changes"]["next_year_gap"] for p in result["pairs"] if p["changes"]["next_year_gap"]]
        self.assertEqual(nonzero,[22000,-5])
        self.assertEqual(len(result["amounts"]),24)

    def test_extra_replay(self):
        for row in read_csv(DATA/"extra.csv"):
            observed=bool(topics(row["summary1"]) & topics(row["summary2"]))
            self.assertEqual(observed,row["recurs"]=="1")
        self.assertFalse(topics("사고율 증가") & topics("사고율 예측"))
        self.assertFalse(topics("수요추계") & topics("수입액 전망"))
