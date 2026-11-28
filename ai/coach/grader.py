"""grade-explanation skill: grade 3 times, majority verdict, report the spread."""
from collections import Counter
from .llm import parse_json

SYS = ("Grade a student's written explanation ONLY against the source passage. "
       "correct = main idea and key terms agree; partial = right idea but a key part missing; wrong = contradicts or unrelated; "
       "'not found' if the passage does not cover the concept. "
       "Return JSON only: {\"verdict\":\"correct|partial|wrong|not found\",\"missing\":[str],\"page\":int,\"comment\":str}")

def grade(llm, concept, page, passage, answer, repeats=3):
    runs = []
    for _ in range(repeats):
        r = parse_json(llm.chat(SYS, f"Concept: {concept}\n[page {page}]\n{passage}\n\nStudent explanation:\n{answer}", temperature=0.0))
        r["page"] = page; runs.append(r)
    votes = Counter(r["verdict"] for r in runs)
    verdict, n = votes.most_common(1)[0]
    final = next(r for r in runs if r["verdict"] == verdict)
    return {**final, "verdict": verdict, "agreement": f"{n}/{repeats}", "votes": dict(votes)}
