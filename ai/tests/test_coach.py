import os, sys, tempfile, unittest, datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
from fake_llm import FakeLLM
from coach.pdf_reader import read_pdf_pages, chunk_pages, read_text_pages
from coach.session import Coach
from coach import tools
from coach.memory import Memory

def make_pdf(path):
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(path)
    for t in ["A pipeline splits work into stages. Each stage handles one step of an instruction.",
              "Cache memory is small and fast. It keeps recently used data close to the processor."]:
        c.drawString(72, 750, t); c.showPage()
    c.save()

class T(unittest.TestCase):
    def setUp(self):
        self.pdf = os.path.join(tempfile.mkdtemp(), "m.pdf"); make_pdf(self.pdf)
        self.pages = read_pdf_pages(self.pdf)
    def test_pages_and_chunks(self):
        self.assertEqual([p for p, _ in self.pages], [1, 2])
        self.assertTrue(all(c.page in (1, 2) for c in chunk_pages(self.pages)))
    def test_retrieval_finds_right_page(self):
        c = Coach(FakeLLM(), self.pages)
        self.assertEqual(c.store.search("cache memory fast", 1)[0][0].page, 2)
    def test_invented_and_wrong_page_questions_are_dropped(self):
        c = Coach(FakeLLM(), self.pages)
        qs, st = c.quiz("pipeline stages", n=5)
        self.assertEqual(len(qs), 1); self.assertEqual(st["generated"], 3); self.assertEqual(st["dropped_evidence"], 2)
    def test_plan_drops_invented_pages(self):
        plan = Coach(FakeLLM(), self.pages).plan("learn pipelines")
        self.assertEqual(plan["blocks"][0]["pages"], [1]); self.assertEqual(plan["blocks"][0]["minutes"], 50)
    def test_grader_majority(self):
        c = Coach(FakeLLM(), self.pages); task = c.explain_task("pipeline")
        g = c.grade_explanation(task, "stages")
        self.assertEqual((g["verdict"], g["agreement"]), ("partial", "3/3"))
    def test_tools_and_privacy(self):
        s = tools.score(4, 5); self.assertEqual(s["percent"], 80)
        rec = tools.calendar_record("2026-11-28", "COMP", s, True, ["cache", "cache"])
        self.assertEqual(set(rec), {"date", "subject", "score", "goal_completed", "missed"})
        self.assertEqual(tools.partner_view(rec), {"status": "done", "score": 80, "goal_completed": True})
        self.assertEqual(tools.partner_view(None), {"status": "not taken"})
        self.assertEqual(tools.run_tool_call('{"tool":"score","args":{"correct":1,"total":2}}')["percent"], 50)
    def test_streak_with_freeze(self):
        self.assertEqual(tools.update_streak(["2026-11-25", "2026-11-26"], "2026-11-27")["streak"], 3)
        r = tools.update_streak(["2026-11-24", "2026-11-26"], "2026-11-27"); self.assertEqual((r["streak"], r["freeze_used"]), (3, True))
        self.assertEqual(tools.update_streak(["2026-11-20"], "2026-11-27")["streak"], 1)
    def test_memory_spaced_review(self):
        m = Memory(); m.add_missed(["cache"], "2026-11-20")
        self.assertEqual(m.due("2026-11-20"), []); self.assertEqual(m.due("2026-11-21"), ["cache"])
        m.mark_reviewed("cache"); self.assertEqual(m.due("2026-11-22"), []); self.assertEqual(m.due("2026-11-23"), ["cache"])
    def test_text_pages(self):
        self.assertEqual(len(read_text_pages("a\fb")), 2)

if __name__ == "__main__": unittest.main()
