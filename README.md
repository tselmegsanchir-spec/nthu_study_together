# NTHU StudyBuddy

Study next to a real person in the NTHU library on one shared Pomodoro timer. Site: https://tselmegsanchir-spec.github.io/nthu_study_together/ (English + 繁體中文).

## What is in this repo
- `index.html` — the whole web app (HTML, Tailwind CDN, vanilla JS, Firebase Realtime Database).
- `ai/` — StudyBuddy Coach, the AI layer prototype (RAG, quiz + critic, grader, tools, memory, evaluation). Runs in Colab. See `ai/README.md`.
- `firebase-rules.json` — database rules for the demo, including the `coach`, `pairs`, `pairstreak`, and new `plans` paths. **Paste into Firebase Console > Realtime Database > Rules > Publish.** Without it the new paths are refused and results stay on the device only.
- `tests/check_site.py` — offline checks for `index.html` (syntax, translation keys, Coach/Calendar/Pair logic on a fake database).
- `main.js` — old leftover from an early version; the site does not use it.

## New: Coach & Calendar tab (final plan, step 3)
- Month calendar: 🟣 days you studied, 🟢/🟡/🔴 Coach quiz score.
- Save a Coach result (subject, score, goal done, missed topics) or paste the JSON printed by the Coach prototype.
- Study buddy result: your buddy sees only your score and whether you finished your goal, or "not taken". Pair streak grows when both finished on the same day (one missed day forgiven).
- Missed topics from the last 8 days appear under "Review next time".
- Lobby: rooms older than 3 hours are hidden; you can delete your own room.

## New: Library Pulse and Study Plans
- **Library Pulse:** `.github/workflows/library.yml` runs every 30 min, `scripts/fetch_library.py` reads the library's own public headcount endpoints (Main, Moonlight, HS Branch) into `data/library.json`; the home page shows it. Run the workflow once by hand (Actions > library-pulse > Run workflow). Unofficial endpoints: ask the library for permission.
- **Study Plans** (Study Lobby tab): announce "I'll sit at HH:MM at library X". One partner presses "I'm in". Check-in opens 10 min before the start; the host opens a private QR room that only the partner sees, and the plan disappears when the session starts. Plans hide 30 min after the start time. Needs the updated `firebase-rules.json` to be published.

## New: Self-check Quiz (Coach tab)
Check that you really learned. After a session: copy the AI prompt, give it to your own AI (ChatGPT/Claude/Gemini) with the file you studied, paste the JSON answer (or pick a .json file), review/untick questions and fix the correct option, then take the quiz (1-10 multiple-choice questions). Correctness is checked in the browser against the key in the JSON. The score is saved to your Coach calendar (goal = score >= 60); a buddy from the last 2 days sees only the score and goal. Questions and files never leave your device and no AI key is stored in the site. The preview hides the answer key (a collapsed section lets you fix a wrong key before you start). If the AI key was wrong, press "AI key is wrong" after the quiz and the score, calendar and buddy score update.

## Known limits
Rules are open for a class demo; scores can be faked and the 6-digit code is readable in the database. Quiz scores are typed in or pasted by the student, because the AI part runs in Colab and is not connected to the website yet (a public page cannot hold the Groq key).
