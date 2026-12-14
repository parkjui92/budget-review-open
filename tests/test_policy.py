import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from policy_compare import BENCH, NOTICE, ROOT, compare, count, read_csv


class PolicyTests(unittest.TestCase):
    def test_samples(self):
        cases = {}
        for p in (BENCH / "inputs").glob("*.txt"):
            text = p.read_text()
            self.assertTrue(text.startswith("/budget-review-open:report-writing\n"))
            rows = json.loads(text.splitlines()[-1])
            self.assertEqual(len(rows), 3)
            for row in rows:
                self.assertEqual(set(row), {"id", "stage", "ministry", "item", "section", "table_row",
                                            "unit", "values", "calculated", "evidence"})
                if p.stem.startswith("more"):
                    continue
                self.assertNotIn(row["id"], cases)
                example = read_csv(ROOT / "examples" / (row["stage"] + ".csv"))[int(row["id"][1:])-1]
                self.assertEqual(row["section"], example["source"] + " p." + example["page"])
                self.assertEqual(row["ministry"], example["ministry"])
                cases[row["id"]] = row
        reference = compare(BENCH / "reference.csv", BENCH / "ratings.csv")
        self.assertEqual(set(cases), {row["issue"].split(".")[0] for row in reference})
        for label, expected in [("평가", [(20,7,6,7,0,5,12), (20,8,5,7,0,5,12)]),
                                ("보완", [(11,2,3,6,0,1,6), (11,4,4,3,0,1,6)])]:
            group = [row for row in reference if row["group"] == label]
            self.assertEqual([count(group, v) for v in ("before","after")], expected)
        for row in read_csv(BENCH / "audit.csv"):
            self.assertIn(row["case"], cases)
            self.assertIn(row["version"], {"before","after"})
            self.assertIn(row["finding"], {"유보","오류"})
        self.assertIn(NOTICE, (ROOT / "docs/judgment-results.md").read_text())

    def test_retest(self):
        rows = compare(BENCH / "reference.csv", BENCH / "retest.csv", group="평가")
        self.assertEqual(count(rows, "before"), (20,8,3,9,0,5,12))
        self.assertEqual(count(rows, "after"), (20,10,3,7,0,6,12))
        more = compare(BENCH / "reference.csv", BENCH / "more.csv", ("draft",), group="평가")
        self.assertEqual(count(more, "draft"), (20,12,7,1,0,8,12))
        changed = set()
        for n in range(1, 5):
            def batch(tag):
                data = (BENCH / "inputs" / f"{tag}{n}.txt").read_text()
                return json.loads(data.splitlines()[-1])
            for a, b in zip(batch("test"), batch("more"), strict=True):
                self.assertEqual(a, dict(b, evidence=a["evidence"]))
                self.assertTrue(b["evidence"].startswith(a["evidence"]))
                if a != b:
                    changed.add(a["id"])
        self.assertEqual(changed, {"B02","B06","B13","S06","S14"})

    def test_missing_duplicate_unknown_and_blank(self):
        with TemporaryDirectory() as tmp:
            ref = Path(tmp) / "ref.csv"
            marks = Path(tmp) / "marks.csv"
            ref.write_text("issue,group,reference,missing_context\nX.1,시험,규모 조정,없음\nX.2,시험,성과 점검,자료\n")
            header = "issue,draft,rationale_draft\n"
            good = "X.1,반대,증액 대신 삭감\nX.2,부분,대상만 확인\n"
            marks.write_text(header + good)
            self.assertEqual(count(compare(ref, marks, ("draft",)), "draft"), (2,0,1,0,1,0,1))
            for broken in (good.splitlines()[0], good + good, good.replace("부분", "중간"),
                           good.replace("대상만 확인"," "), good.replace("X.1","X.3")):
                marks.write_text(header + broken)
                with self.assertRaises(ValueError):
                    compare(ref, marks, ("draft",))
