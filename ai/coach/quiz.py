"""make-quiz skill: generate -> critic (LLM) -> evidence check (code). Drops anything unsupported."""
import json
from .llm import parse_json
from .pdf_reader import norm

LANG = {"en": "English", "zh": "Traditional Chinese (繁體中文)"}

GEN = ("You write quiz questions ONLY from the passages given. Never use outside knowledge. "
       "Return JSON only: {\"questions\":[{\"page\":int,\"question\":str,\"answer\":str,"
       "\"evidence\":str (a sentence copied VERBATIM from that page),\"topic\":str (2-4 words)}]}")
CRIT = ("You are a strict checker. For each question read ONLY the cited passage and decide if the passage "
        "contains the answer. Return JSON only: {\"checks\":[{\"i\":int,\"supported\":bool,\"why\":str}]}")

def passages_text(passages):
    return "\n\n".join(f"[page {c.page}]\n{c.text}" for c in passages)

def evidence_ok(q, pages_by_no):
    ev = norm(q.get("evidence", ""))
    page = pages_by_no.get(q.get("page"))
    return bool(ev) and page is not None and ev in norm(page)

def make_quiz(llm, passages, pages_by_no, n=5, lang="en", use_critic=True):
    raw = parse_json(llm.chat(GEN, f"Language: {LANG[lang]}\nWrite {n} questions.\n\n{passages_text(passages)}"))
    qs = raw.get("questions", [])
    stats = {"generated": len(qs), "dropped_evidence": 0, "dropped_critic": 0}
    kept = []
    for q in qs:
        if evidence_ok(q, pages_by_no): kept.append(q)
        else: stats["dropped_evidence"] += 1
    if use_critic and kept:
        payload = [{"i": i, "page": q["page"], "question": q["question"], "answer": q["answer"]} for i, q in enumerate(kept)]
        ctx = "\n\n".join(f"[page {p}]\n{pages_by_no[p]}" for p in sorted({q["page"] for q in kept}))
        checks = parse_json(llm.chat(CRIT, f"Questions:\n{json.dumps(payload, ensure_ascii=False)}\n\nPassages:\n{ctx}"))
        ok = {c["i"] for c in checks.get("checks", []) if c.get("supported")}
        stats["dropped_critic"] = len(kept) - len(ok)
        kept = [q for i, q in enumerate(kept) if i in ok]
    return kept[:n], stats
