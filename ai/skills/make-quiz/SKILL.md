---
name: make-quiz
description: Write 5-10 quiz questions from retrieved page text, each with page number and a verbatim evidence quote; then critique them.
---
# make-quiz
Input: list of passages `{page, text}` retrieved from the student's material, language (en or zh-TW), number of questions.
Steps:
1. Write each question so it can be answered from ONE passage. Give `page`, `question`, `answer`, `evidence` (a verbatim sentence copied from that passage), `topic` (2-4 words).
2. Return JSON only: `{"questions":[...]}`.
3. Critic pass (second call): for each question answer `supported` true/false by reading only the cited passage, and say why. Questions with supported=false are dropped.
4. Code pass: drop any question whose `evidence` is not a substring of the cited page (after whitespace normalisation).
Do not ask about anything outside the passages. If fewer than the requested number are supportable, return fewer.
