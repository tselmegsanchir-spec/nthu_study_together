---
name: grade-explanation
description: Grade a 2-3 sentence written explanation against the source passage as correct, partial or wrong, citing the page.
---
# grade-explanation
Input: concept, source passage with page, the student's explanation.
Rubric: correct = the main idea and key terms agree with the passage; partial = right idea but a key part is missing; wrong = contradicts the passage or is unrelated.
Return JSON only: `{"verdict":"correct|partial|wrong","missing":[...],"page":N,"comment":"one sentence"}`.
Use only the passage. If the passage does not cover the concept, return verdict "not found".
The grader is run 3 times; code takes the majority verdict and reports the spread.
