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
        if "strict checker" in system and "<answer>" in user:
            return json.dumps({"supported": "ZZCRIT" not in getattr(self, "q", ""), "why": "fake"})
        if "strict checker" in system:
            n = len(re.findall(r'"i":', user))
            return json.dumps({"checks": [{"i": i, "supported": True, "why": "ok"} for i in range(n)]})
        if "study plan" in system:
            return json.dumps({"blocks": [{"minutes": 25, "pages": [1, 77], "task": "Read basics"}]})
        if "Grade a student" in system:
            return json.dumps({"verdict": "partial", "missing": ["key term"], "page": 1, "comment": "ok"})
        if "Answer the question ONLY" in system:
            return json.dumps({"answer": "not found", "page": None})
        if "site guide" in system:
            # picks the first context entry and answers with its stored text; a magic word triggers bad behaviour
            ents = re.findall(r'<entry id="([a-z-]+)">\nQ: .*?\nA: (.*?)\n</entry>', user, re.S)
            q = re.search(r"<question>(.*?)</question>", user, re.S).group(1)
            self.q = q
            if "ZZNUM" in q: return json.dumps({"answer": "It lasts 9999 minutes.", "used": [ents[0][0]]})
            if "ZZJSON" in q: return "sorry, no json here"
            if "ZZIDS" in q: return json.dumps({"answer": "ok", "used": ["not-an-entry"]})
            if "ZZEMPTY" in q: return json.dumps({"answer": "", "used": []})
            if "ZZHTML" in q: return json.dumps({"answer": "<b>hi</b>", "used": [ents[0][0]]})
            if "ZZCRIT" in q: return json.dumps({"answer": ents[0][1], "used": [ents[0][0]]})
            return json.dumps({"answer": ents[0][1], "used": [ents[0][0]]})
        raise AssertionError("unknown prompt")
