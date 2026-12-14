from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import panel


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.cases={"x":{"title":"시범","year":"2025","facts":{"L3":"현액 120","L7":"이월 40"}}}
        self.files={r:f"x|L3|유지|현액 120|{r} 검토|확인 전" for r in panel.ROLES}
        self.marks={("x",r):("유보","추가 자료") for r in panel.ROLES}

    def test_no_silent_gaps(self):
        for response in ("", "x|L9|유지|x|y|z", "x|L3|시정|L7|y|z",
                         "x|L3|확정|x|y|z", "x|L3|유지|x||z",
                         "x|L3|유지|x|y|z\nx|L3|유지|a|b|c"):
            with self.assertRaises(ValueError):
                panel.parse(response,self.cases)

    def test_conflict(self):
        self.files["finance"]="x|L3|축소|이월 40|조정|확인"
        case=panel.reconcile(self.cases,self.files)["results"]["x"]
        self.assertTrue(case["conflict"])
        self.assertEqual(case["accepted"],[])
        self.assertEqual(case["opinions"]["finance"]["verify_numbers"],{"40":["L7"]})
        self.marks["x","finance"]=("채택","확인")
        self.marks["x","policy"]=("채택","확인")
        with self.assertRaises(ValueError):
            panel.reconcile(self.cases,self.files,self.marks)

    def test_separation(self):
        with self.assertRaises(ValueError):
            panel.reconcile(self.cases,{"law":"의견"})
        self.files["policy"]=self.files["finance"]
        with self.assertRaises(ValueError):
            panel.reconcile(self.cases,self.files)

    def test_assertion(self):
        self.files["law"]="x|L7|시정|위법이다|환수|징수"
        self.marks["x","law"]=("채택","제재")
        with self.assertRaises(ValueError):
            panel.reconcile(self.cases,self.files,self.marks)

    def test_equal_facts(self):
        prompts=[panel.prompt(self.cases,r) for r in panel.ROLES]
        self.assertEqual(len(set(prompts)),6)
        self.assertEqual(len({t.splitlines()[-1] for t in prompts}),1)

    def test_followup(self):
        result=panel.reconcile(self.cases,self.files,self.marks)
        self.assertEqual(result["results"]["x"]["uncited"],["L7"])
        self.assertIn('"missing": ["L7"]',panel.followup(result))
        self.assertNotIn("finance 검토",panel.followup(result))
        self.marks["x","law"]=("확인","예외 확인")
        result=panel.reconcile(self.cases,self.files,self.marks)
        self.assertEqual(result["results"]["x"]["requests"],["예외 확인"])
        self.assertEqual(result["results"]["x"]["accepted"],[])
