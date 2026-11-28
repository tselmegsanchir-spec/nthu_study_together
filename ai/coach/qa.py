"""Honesty test helper: answer ONLY from retrieved passages, otherwise say 'not found'."""
from .llm import parse_json

SYS = ("Answer the question ONLY from the passages. If the passages do not contain the answer, "
       "reply with answer \"not found\". Return JSON only: {\"answer\":str,\"page\":int|null}")

def answer_from_material(llm, store, question):
    hits = [c for c, _ in store.search(question, 4)]
    ctx = "\n\n".join(f"[page {c.page}]\n{c.text}" for c in hits)
    return parse_json(llm.chat(SYS, f"Question: {question}\n\n{ctx}", temperature=0.0))
