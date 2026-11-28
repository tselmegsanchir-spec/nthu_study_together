"""After hand-labelling the CSVs (fill the (1/0) columns), compute the shares.  python ai/eval/score_labels.py"""
import csv, os
OUT = os.path.join(os.path.dirname(__file__), "out")
def share(fn, col):
    p = os.path.join(OUT, fn)
    if not os.path.exists(p): return None
    rows = [r for r in csv.DictReader(open(p, encoding="utf-8-sig")) if r[col].strip() in ("0", "1")]
    return (sum(r[col] == "1" for r in rows), len(rows)) if rows else None
for fn in ("questions_with_critic.csv", "questions_without_critic.csv"):
    for col in ("supported_by_page(1/0)", "cited_page_contains_answer(1/0)", "language_ok(1/0)"):
        s = share(fn, col); print(f"{fn:34s} {col:34s}", f"{s[0]}/{s[1]} = {100*s[0]/s[1]:.0f}%" if s else "not labelled yet")
