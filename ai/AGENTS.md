# AGENTS.md — StudyBuddy Coach (rules for any AI agent working here)

## Purpose
Turn "we sat together" into evidence that "we actually studied". The Coach plans a session, asks a quiz and grades a short written explanation, using ONLY the student's own uploaded material.

## Hard rules (never break)
1. Never invent content. Every question and every grade must be backed by text from the uploaded material.
2. Always cite the page number. A question without a page and a verbatim evidence quote is dropped by code.
3. If the answer is not in the material, say `not found`. Do not guess.
4. Numbers (score, streak, minutes) are computed by Python tools, never by the language model.
5. Files are not stored on a server. Material lives in memory for the session. Only date, score, goal-completed flag and names of missed topics may be saved.
6. The partner sees only the score and "goal completed / not taken", never the material or the answers.
7. No public leaderboard. Scores are shown only inside the pair.
8. Output language follows the site (English or Traditional Chinese) and matches the material. Never Mongolian on the site.
9. No API keys in the repo. Keys are read from the environment variable `GROQ_API_KEY` (Colab secret).

## Skills
- `skills/make-quiz/SKILL.md` — write questions with page and evidence, then critique them.
- `skills/grade-explanation/SKILL.md` — grade a written explanation as correct / partial / wrong against the source.

## Loop (see README for the diagram)
upload → chunk by page → index → plan → (break question) → quiz → critic (LLM) + evidence check (code) → drop bad questions → written explanation → grade (repeat 3x) → tools: score, calendar, streak, memory.

## Checks before delivering
Run `python -m unittest discover -s ai/tests` (uses a fake LLM, no network). Real quality is measured by `ai/eval/` on the 9 course PDFs.
