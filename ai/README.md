# StudyBuddy Coach (AI layer prototype)

Implements the AI layer of the final proposal. Questions and grades come only from the student's own PDF, with page numbers.

```
PDF -> pages -> chunks -> embeddings (vector store, in memory)
   -> Plan (blocks of 50 min, invented pages removed by code)
   -> Quiz: LLM writes question + page + verbatim evidence
        -> Critic LLM checks it against the cited page
        -> Code checks evidence is really on that page   (drops anything unsupported)
   -> Written explanation -> grader x3 -> majority verdict (correct / partial / wrong / not found)
   -> Tools (Python): score, pair streak with freeze, calendar record
   -> Memory: missed topics, review after 1, 3, 7 days
```

| Proposal item | File |
|---|---|
| RAG (page metadata, chunks, vector store) | `coach/pdf_reader.py`, `coach/embed.py` |
| Reflection (critic + code check) | `coach/quiz.py` |
| Planning | `coach/planner.py` |
| Tool Use (JSON request, Python computes) | `coach/tools.py` |
| Memory | `coach/memory.py` |
| Harness: AGENTS.md and skills | `AGENTS.md`, `skills/make-quiz`, `skills/grade-explanation` |
| Evaluation plan (section 8) | `eval/run_eval.py`, `eval/score_labels.py` |
| Demo UI | `app.py` (Gradio), `StudyBuddy_Coach.ipynb` (Colab) |

## Run
1. Open `StudyBuddy_Coach.ipynb` in Google Colab. Add `GROQ_API_KEY` in Colab Secrets. Run the cells.
2. Evaluation: put the 9 course PDFs in `course_pdfs/`, run `python ai/eval/run_eval.py --pdfs course_pdfs/ --lang zh`, fill the `(1/0)` columns in `ai/eval/out/*.csv` by hand, then `python ai/eval/score_labels.py`. For the grader test copy `eval/explanations.example.json` to `eval/explanations.json` and add 15 hand-labelled explanations.

## What is verified and what is not
- Verified offline with a fake LLM (`python -m unittest discover -s ai/tests`, 9 tests): page reading and chunking, retrieval of the right page, dropping of invented evidence and wrong pages, plan page cleanup, grader majority vote, score, streak with freeze, partner view privacy, spaced-review memory.
- NOT verified: real gpt-oss-120b output quality, Chinese-slide quality, Groq/AISuite call details, sentence-transformers embeddings, the Gradio screen. These need a real run in Colab. The numbers for the evaluation section do not exist yet.
