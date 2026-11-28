"""Planning: turn the material's structure and the student's goal into a 1-2 hour plan (3-4 Pomodoro blocks)."""
from .llm import parse_json

SYS = ("Make a study plan from the page list and the student's goal. Use ONLY the given pages. "
       "Return JSON only: {\"blocks\":[{\"minutes\":int,\"pages\":[int],\"task\":str}]}. "
       "Each block is one 50-minute focus block; 2 to 4 blocks; order from basics to details.")

def make_plan(llm, pages, goal, lang="en"):
    outline = "\n".join(f"p{p}: {t[:80]}" for p, t in pages if t)
    plan = parse_json(llm.chat(SYS, f"Language: {'Traditional Chinese' if lang=='zh' else 'English'}\nGoal: {goal}\n\n{outline}"))
    valid = {p for p, _ in pages}
    for b in plan["blocks"]:
        b["pages"] = [p for p in b["pages"] if p in valid]   # code removes invented pages
        b["minutes"] = 50
    return plan
