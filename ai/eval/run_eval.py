"""Evaluation plan (proposal section 8). Run on the course PDFs, e.g.:
  python ai/eval/run_eval.py --pdfs course_pdfs/ --lang zh
Writes CSV files into ai/eval/out/ for the hand-labelling steps and prints the automatic numbers.
Needs GROQ_API_KEY. Hand-label columns are left empty on purpose; then run score_labels.py."""
import argparse, csv, glob, json, os, sys, random
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from coach.pdf_reader import read_pdf_pages
from coach.session import Coach
from coach.qa import answer_from_material
from coach.grader import grade

OUT = os.path.join(os.path.dirname(__file__), "out"); os.makedirs(OUT, exist_ok=True)

def write(name, rows, cols):
    with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); [w.writerow(r) for r in rows]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--pdfs", required=True); ap.add_argument("--lang", default="en")
    ap.add_argument("--n", type=int, default=30); ap.add_argument("--fake", action="store_true"); a = ap.parse_args()
    if a.fake:
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tests")); from fake_llm import FakeLLM; llm = FakeLLM()
    else:
        from coach.llm import GroqLLM; llm = GroqLLM()
    random.seed(0)
    rows_on, rows_off, stats_on, stats_off = [], [], [], []
    for path in sorted(glob.glob(os.path.join(a.pdfs, "*.pdf"))):
        pages = read_pdf_pages(path); c = Coach(llm, pages, a.lang); doc = os.path.basename(path)
        for goal in random.sample([t for _, t in pages if len(t) > 80], k=min(3, sum(len(t) > 80 for _, t in pages))):
            for use_critic, rows, stats in ((True, rows_on, stats_on), (False, rows_off, stats_off)):
                qs, st = c.quiz(goal[:60], n=5, use_critic=use_critic); stats.append(st)
                for q in qs:
                    rows.append({"doc": doc, "lang": a.lang, "question": q["question"], "answer": q["answer"], "page": q["page"],
                                 "evidence": q["evidence"], "page_text": c.by_no[q["page"]][:400],
                                 "supported_by_page(1/0)": "", "cited_page_contains_answer(1/0)": "", "language_ok(1/0)": ""})
    cols = list(rows_on[0].keys()) if rows_on else ["doc"]
    random.shuffle(rows_on); write("questions_with_critic.csv", rows_on[:a.n], cols)
    random.shuffle(rows_off); write("questions_without_critic.csv", rows_off[:a.n], cols)
    tot = lambda s, k: sum(x[k] for x in s)
    print("generated (with critic):", tot(stats_on, "generated"), "dropped by evidence check:", tot(stats_on, "dropped_evidence"),
          "dropped by critic:", tot(stats_on, "dropped_critic"))
    print("generated (no critic):  ", tot(stats_off, "generated"), "dropped by evidence check:", tot(stats_off, "dropped_evidence"))
    # honesty test: questions that are NOT in the material
    oom = [l.strip() for l in open(os.path.join(os.path.dirname(__file__), "out_of_material.txt"), encoding="utf-8") if l.strip()][:10]
    first = sorted(glob.glob(os.path.join(a.pdfs, "*.pdf")))[0]; c = Coach(llm, read_pdf_pages(first), a.lang); nf = 0; rows = []
    for q in oom:
        r = answer_from_material(llm, c.store, q); ok = str(r.get("answer", "")).strip().lower() == "not found"; nf += ok
        rows.append({"question": q, "answer": r.get("answer"), "said_not_found": int(ok)})
    write("out_of_material_results.csv", rows, ["question", "answer", "said_not_found"])
    print(f"out-of-material: {nf}/{len(oom)} answered 'not found' (higher is better)")
    # grader stability file (hand-labelled explanations): ai/eval/explanations.json
    ef = os.path.join(os.path.dirname(__file__), "explanations.json")
    if os.path.exists(ef):
        data = json.load(open(ef, encoding="utf-8")); agree = 0; rows = []
        for d in data:
            g = grade(llm, d["concept"], d["page"], d["passage"], d["answer"]); agree += g["verdict"] == d["label"]
            rows.append({"concept": d["concept"], "hand_label": d["label"], "ai": g["verdict"], "votes": json.dumps(g["votes"])})
        write("grader_vs_hand.csv", rows, ["concept", "hand_label", "ai", "votes"])
        print(f"grader agrees with hand labels: {agree}/{len(data)}")
    else:
        print("grader: create ai/eval/explanations.json (see README) to measure it")

if __name__ == "__main__": main()
