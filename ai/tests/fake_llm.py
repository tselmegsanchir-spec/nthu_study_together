"""Deterministic fake LLM for offline tests: it deliberately emits one good, one invented and one bad-page question."""
import json, re

class FakeLLM:
    def chat(self, system, user, temperature=0.2):
        if "write quiz questions" in system:
            pages = re.findall(r"\[page (\d+)\]\n(.*?)(?=\n\n\[page|\Z)", user, re.S)
            p, text = pages[0]
            first = re.split(r"(?<=[.!?])\s", text.strip())[0]
            qs = [{"page": int(p), "question": "What does the page say?", "answer": first, "evidence": first, "topic": "main idea"},
                  {"page": int(p), "question": "Invented?", "answer": "x", "evidence": "This sentence is not on the page at all.", "topic": "ghost"},
                  {"page": 999, "question": "Wrong page?", "answer": "x", "evidence": first, "topic": "ghost2"}]
            return json.dumps({"questions": qs})
        if "strict checker" in system:
            n = len(re.findall(r'"i":', user))
            return json.dumps({"checks": [{"i": i, "supported": True, "why": "ok"} for i in range(n)]})
        if "study plan" in system:
            return json.dumps({"blocks": [{"minutes": 25, "pages": [1, 77], "task": "Read basics"}]})
        if "Grade a student" in system:
            return json.dumps({"verdict": "partial", "missing": ["key term"], "page": 1, "comment": "ok"})
        if "Answer the question ONLY" in system:
            return json.dumps({"answer": "not found", "page": None})
        raise AssertionError("unknown prompt")
