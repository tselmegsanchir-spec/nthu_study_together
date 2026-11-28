"""Tool Use: the LLM may only emit a JSON request; Python does the maths and saves records (rule 4)."""
import datetime, json

def score(correct: int, total: int) -> dict:
    return {"correct": correct, "total": total, "percent": round(100 * correct / total) if total else 0}

def update_streak(days: list, today: str, freeze_available: bool = True) -> dict:
    """days: ISO dates when BOTH partners finished. One missed day per week is forgiven (like StudyBuddy)."""
    d = sorted({datetime.date.fromisoformat(x) for x in days} | {datetime.date.fromisoformat(today)})
    streak, used = 1, False
    for a, b in zip(reversed(d[:-1]), reversed(d[1:])):
        gap = (b - a).days
        if gap == 1: streak += 1
        elif gap == 2 and freeze_available and not used: streak += 1; used = True
        else: break
    return {"streak": streak, "freeze_used": used}

def calendar_record(date, subject, scored, goal_done, missed_topics):
    """Only this is allowed to leave the browser/session: no files, no answers."""
    return {"date": date, "subject": subject, "score": scored["percent"], "goal_completed": bool(goal_done),
            "missed": sorted(set(missed_topics))}

def partner_view(rec) -> dict:
    """What the partner sees: score and whether the goal was completed (or 'not taken'). Nothing else."""
    if rec is None:
        return {"status": "not taken"}
    return {"status": "done", "score": rec["score"], "goal_completed": rec["goal_completed"]}

TOOLS = {"score": score, "update_streak": update_streak}

def run_tool_call(text: str):
    req = json.loads(text)
    return TOOLS[req["tool"]](**req["args"])
