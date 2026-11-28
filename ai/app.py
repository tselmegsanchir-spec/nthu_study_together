"""Gradio prototype: upload PDF -> plan -> quiz -> explanation grading -> result record.
Run in Colab:  !pip install -q pypdf gradio "aisuite[groq]" sentence-transformers scikit-learn
               import os; from google.colab import userdata; os.environ['GROQ_API_KEY']=userdata.get('GROQ_API_KEY')
               !python ai/app.py   (or use the notebook ai/StudyBuddy_Coach.ipynb)"""
import datetime, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import gradio as gr
from coach.llm import GroqLLM
from coach.pdf_reader import read_pdf_pages
from coach.session import Coach
from coach.memory import Memory

llm = None; state = {"coach": None, "quiz": [], "task": None, "memory": Memory()}

def load(file, goal, lang):
    global llm
    llm = llm or GroqLLM()
    pages = read_pdf_pages(file.name if hasattr(file, "name") else file)
    state["coach"] = Coach(llm, pages, "zh" if lang.startswith("繁") else "en")   # material stays in memory only
    plan = state["coach"].plan(goal)
    return "\n".join(f"Block {i+1} (50 min): pages {b['pages']} - {b['task']}" for i, b in enumerate(plan["blocks"]))

def make_quiz(goal):
    qs, st = state["coach"].quiz(goal, n=5); state["quiz"] = qs
    text = "\n\n".join(f"Q{i+1}. {q['question']}   (page {q['page']})" for i, q in enumerate(qs))
    return text + f"\n\n[checks: generated {st['generated']}, dropped by evidence {st['dropped_evidence']}, dropped by critic {st['dropped_critic']}]"

def show_answers():
    return "\n".join(f"Q{i+1}: {q['answer']}  [page {q['page']}: \"{q['evidence']}\"]" for i, q in enumerate(state["quiz"]))

def explain_task(topic):
    state["task"] = state["coach"].explain_task(topic); t = state["task"]
    return f"Explain \"{t['concept']}\" in 2-3 sentences (source page {t['page']})."

def grade_it(answer):
    g = state["coach"].grade_explanation(state["task"], answer)
    return f"{g['verdict']} (agreement {g['agreement']}) - {g.get('comment','')}  [page {g['page']}]"

def finish(correct, subject, goal_done):
    today = datetime.date.today().isoformat(); qs = state["quiz"]
    topics = [q["topic"] for q in qs][int(correct):]           # simple rule: topics of unanswered-correctly questions
    state["memory"].add_missed(topics, today)
    rec = Coach.finish(today, subject, int(correct), len(qs), goal_done, topics)
    return json.dumps({"saved_record (goes to Firebase)": rec, "review_next_time": state["memory"].due(today)}, ensure_ascii=False, indent=1)

with gr.Blocks(title="StudyBuddy Coach") as demo:
    gr.Markdown("# StudyBuddy Coach\nQuestions and grades come only from your own material, with page numbers.")
    f = gr.File(label="Slides or notes (PDF)"); goal = gr.Textbox(label="What will I learn today?"); lang = gr.Radio(["English", "繁體中文"], value="English", label="Language")
    plan = gr.Textbox(label="Plan", lines=4); gr.Button("1. Make plan").click(load, [f, goal, lang], plan)
    q = gr.Textbox(label="Quiz", lines=8); gr.Button("2. Make quiz").click(make_quiz, goal, q)
    a = gr.Textbox(label="Answer key (check yourself)", lines=5); gr.Button("Show answers").click(show_answers, None, a)
    topic = gr.Textbox(label="Concept to explain"); t = gr.Textbox(label="Task"); gr.Button("3. Pick explanation task").click(explain_task, topic, t)
    ans = gr.Textbox(label="Your explanation", lines=3); g = gr.Textbox(label="Grade"); gr.Button("Grade").click(grade_it, ans, g)
    c = gr.Number(label="Questions I got right", value=0); sub = gr.Textbox(label="Subject"); done = gr.Checkbox(label="Goal completed")
    r = gr.Textbox(label="Result record", lines=8); gr.Button("4. Save result").click(finish, [c, sub, done], r)

if __name__ == "__main__":
    demo.launch(share=True)
