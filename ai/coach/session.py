"""One StudyBuddy Coach session end to end (used by app.py, tests and eval)."""
from .pdf_reader import chunk_pages
from .embed import VectorStore
from .planner import make_plan
from .quiz import make_quiz
from .grader import grade
from . import tools

class Coach:
    def __init__(self, llm, pages, lang="en"):
        self.llm, self.pages, self.lang = llm, pages, lang
        self.by_no = {p: t for p, t in pages}
        self.store = VectorStore(chunk_pages(pages))
    def plan(self, goal): return make_plan(self.llm, self.pages, goal, self.lang)
    def break_question(self, topic_hint):
        hits = [c for c, _ in self.store.search(topic_hint, 3)]
        qs, _ = make_quiz(self.llm, hits, self.by_no, n=1, lang=self.lang)
        return qs[0] if qs else None
    def quiz(self, goal, n=5, use_critic=True):
        hits = [c for c, _ in self.store.search(goal, 6)]
        return make_quiz(self.llm, hits, self.by_no, n=n, lang=self.lang, use_critic=use_critic)
    def explain_task(self, topic):
        c = self.store.search(topic, 1)[0][0]
        return {"concept": topic, "page": c.page, "passage": c.text}
    def grade_explanation(self, task, answer):
        return grade(self.llm, task["concept"], task["page"], task["passage"], answer)
    @staticmethod
    def finish(date, subject, correct, total, goal_done, missed):
        s = tools.score(correct, total)
        return tools.calendar_record(date, subject, s, goal_done, missed)
