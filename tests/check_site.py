"""Offline checks for index.html (no network): JS syntax, translation parity, Coach/Calendar/Pair logic with an in-memory fake Firebase.
Run from the repo root:  python3 tests/check_site.py   (needs node, playwright and a Chrome; set CHROME_PATH if needed)"""
import os, re, subprocess, sys, json
from playwright.sync_api import sync_playwright
root = os.path.join(os.path.dirname(__file__), ".."); html = os.path.abspath(os.path.join(root, "index.html"))
src = open(html, encoding="utf-8").read(); bad = 0
def fail(m):
    global bad; bad += 1; print("FAIL", m)
js = re.findall(r"<script>(.*?)</script>", src, re.S)[-1]; open("/tmp/_site.js", "w").write(js)
if subprocess.run(["node", "--check", "/tmp/_site.js"], capture_output=True).returncode: fail("JS syntax")
m = re.search(r"const T=\{\s*en:\{(.*?)\},\s*zh:\{(.*?)\}\s*\};", js, re.S)
keys = lambda b: set(re.findall(r"(?:^|[,\n])\s*([A-Za-z_][A-Za-z0-9_]*):'", b))
en, zh = keys(m.group(1)), keys(m.group(2))
if en != zh: fail(f"translation keys differ: {sorted(en ^ zh)}")
for k in set(re.findall(r'data-[ihp]="([a-z0-9_]+)"', src)) - en: fail("missing key " + k)
if re.search(r"[Ѐ-ӿ]", src): fail("Cyrillic (Mongolian) text found: the site must stay EN + 繁中")

FAKE = r"""
(()=>{const store={};const L={};
const get=p=>p.split('/').filter(Boolean).reduce((o,k)=>o&&o[k],store);
const setv=(p,v)=>{const ks=p.split('/').filter(Boolean);let o=store;ks.slice(0,-1).forEach(k=>o=o[k]=o[k]||{});if(v===null)delete o[ks.at(-1)];else o[ks.at(-1)]=JSON.parse(JSON.stringify(v));fire(p)};
const fire=p=>Object.keys(L).forEach(q=>{if(p.startsWith(q)||q.startsWith(p))L[q].forEach(f=>f(snap(q)))});
const snap=p=>({val:()=>{const v=get(p);return v===undefined?null:JSON.parse(JSON.stringify(v))},key:p.split('/').pop(),numChildren:()=>Object.keys(get(p)||{}).length,forEach:f=>Object.entries(get(p)||{}).forEach(([k,v])=>f({key:k,val:()=>v}))});
const ref=p=>({on(e,f){if(e=='child_added'){setTimeout(()=>Object.entries(get(p)||{}).forEach(([k,v])=>f({key:k,val:()=>v})),0);return}(L[p]=L[p]||[]).push(f);setTimeout(()=>f(snap(p)),0)},off(){delete L[p]},set(v){setv(p,v);return Promise.resolve()},remove(){setv(p,null);return Promise.resolve()},
 once(e,f){f(snap(p));return Promise.resolve(snap(p))},push(v,cb){const k='k'+Math.random().toString(36).slice(2,8);const r=ref(p+'/'+k);r.key=k;if(v!==undefined)setv(p+'/'+k,v);if(cb)cb(null);return r},
 child(c){return ref(p+'/'+c)},onDisconnect(){return{remove(){},set(){},cancel(){}}},transaction(fn,cb){const v=fn(get(p)===undefined?null:get(p));if(v!==undefined)setv(p,v);cb&&cb(null,v!==undefined)}});
window.__store=store;
window.firebase={initializeApp(){},database:()=>Object.assign({ref},{}),auth:()=>({onAuthStateChanged(f){setTimeout(()=>f(null),0)},signOut(){}}),};
window.firebase.database.ServerValue={TIMESTAMP:1};window.firebase.auth.GoogleAuthProvider=function(){};
})();
"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None, args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 390, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(FAKE)
    pg.route("**/*", lambda r: r.abort() if r.request.url.startswith("http") else r.continue_())   # CDNs are not reachable offline
    pg.goto("file://" + html); pg.wait_for_timeout(300)
    pg.evaluate("localStorage.setItem('nthu_tour','1')")
    # personal flow
    pg.evaluate("show('coach')")
    pg.fill("#c-sub", "Algorithms"); pg.fill("#c-score", "80"); pg.fill("#c-miss", "heap, graphs"); pg.check("#c-goal"); pg.uncheck("#c-link")
    pg.click("text=Save result"); pg.wait_for_timeout(200)
    day = pg.evaluate("iso()")
    if "Algorithms" not in pg.inner_text("#cal-day"): fail("day detail missing the saved result")
    if "🟢" not in pg.inner_text("#cal"): fail("calendar dot missing")
    stored = pg.evaluate("Object.values(__store.coach[rid()])")
    if len(stored) != 1 or stored[0]["score"] != 80 or "material" in json.dumps(stored): fail("coach record not stored correctly")
    pg.fill("#c-score", "150"); pg.click("text=Save result")
    if pg.evaluate("S.cr.length") != 1: fail("score 150 should be rejected")
    # import JSON in the format the Python prototype prints
    pg.evaluate("document.getElementById('c-json').parentNode.open=true")
    pg.fill("#c-json", json.dumps({"saved_record (goes to Firebase)": {"date": day, "subject": "COMP", "score": 55, "goal_completed": False, "missed": ["cache"]}, "review_next_time": []}))
    pg.click("text=Fill the form from JSON")
    if pg.input_value("#c-score") != "55" or pg.input_value("#c-sub") != "COMP": fail("JSON import did not fill the form")
    # review list: a result from 2 days ago should show its missed topics
    pg.evaluate("S.cr.push({id:'old1',date:iso(new Date(Date.now()-2*864e5)),subject:'X',score:30,goal:false,missed:['pointers']});renderCoach()")
    if "pointers" not in pg.inner_text("#c-review"): fail("review list missing old missed topic")
    # streak logic
    r = pg.evaluate("[pairStreak(['2026-11-25','2026-11-26','2026-11-27'],'2026-11-27'),pairStreak(['2026-11-24','2026-11-26'],'2026-11-27'),pairStreak(['2026-11-20'],'2026-11-27'),pairStreak([],'2026-11-27'),pairStreak(['2026-11-20','2026-11-23'],'2026-11-23')]")
    if r != [3, 2, 0, 0, 1]: fail(f"pairStreak {r}")
    # pair flow with two users on the same fake database
    pg.evaluate("""()=>{const day=iso();window.__day=day;
      S.lastPair={key:'room1',role:'host',pk:'a__b',buddy:'Bob',date:day};watchPair();}""")
    pg.fill("#c-sub", "A"); pg.fill("#c-score", "90"); pg.check("#c-goal"); pg.check("#c-link"); pg.click("text=Save result"); pg.wait_for_timeout(200)
    if "not taken" not in pg.inner_text("#c-pair"): fail("buddy should show 'not taken' before they answer")
    pg.evaluate("S.lastPair={key:'room1',role:'guest',pk:'a__b',buddy:'Ann',date:iso()};watchPair()")
    pg.fill("#c-sub", "B"); pg.fill("#c-score", "60"); pg.check("#c-link"); pg.click("text=Save result"); pg.wait_for_timeout(300)
    pairs = pg.evaluate("__store.pairs.room1"); days = pg.evaluate("Object.keys(__store.pairstreak.a__b)")
    if set(pairs) != {"r_host", "r_guest"} or set(pairs["r_host"]) != {"score", "goal", "date", "ts"}: fail(f"pair record shape {pairs}")
    if days != [pg.evaluate("__day")]: fail(f"pair day not set {days}")
    if "90%" not in pg.inner_text("#c-pair") or "1 days" not in pg.inner_text("#c-pair"): fail("partner view: " + pg.inner_text("#c-pair"))
    if "heap" in json.dumps(pairs): fail("missed topics leaked to the pair record")
    # old link (>2 days) must not be shared
    pg.evaluate("S.lastPair={key:'room2',role:'host',pk:'c__d',buddy:'Z',date:iso(new Date(Date.now()-5*864e5))};watchPair()")
    pg.fill("#c-score", "70"); pg.click("text=Save result"); pg.wait_for_timeout(200)
    if pg.evaluate("!!(__store.pairs&&__store.pairs.room2)"): fail("result shared for an old session")
    # ---- Study Plans ----
    pg.evaluate("show('lobby')")
    pg.evaluate("openPlan()")
    pg.select_option("#pl-day", index=1); pg.fill("#pl-time", "10:00"); pg.fill("#pl-topic", "Calculus"); pg.select_option("#pl-loc", "hs")
    tomorrow10 = pg.evaluate("planAt($('pl-day').value,'10:00')")
    # tomorrow 10:00 is within 48h of now for any 'now' (at most 34h ahead)
    pg.click("text=Publish plan"); pg.wait_for_timeout(200)
    mine = pg.evaluate("Object.values(__store.plans||{})")
    if len(mine) != 1 or mine[0]["at"] != tomorrow10 or mine[0]["l"] != "hs" or mine[0]["rid"] != pg.evaluate("rid()"): fail(f"plan not stored {mine}")
    if "Calculus" not in pg.inner_text("#plans") or "Cancel my plan" not in pg.inner_text("#plans"): fail("own plan card missing")
    pg.evaluate("openPlan()"); pg.evaluate("$('pl-day').innerHTML='<option value=\"2020-01-01\">x</option>'"); pg.fill("#pl-time", "10:00")
    pg.click("text=Publish plan"); pg.wait_for_timeout(100)
    if pg.evaluate("Object.keys(__store.plans).length") != 1: fail("a plan in the past was accepted")
    pg.evaluate("closeModal('m-plan')")
    pg.evaluate("""()=>{const n=Date.now();
      db.ref('plans/p_open').set({rid:'other1',n:'Amy',a:1,m:'strict',l:'main',topic:'Linear algebra',at:n+36e5,ts:n});
      db.ref('plans/p_full').set({rid:'other2',n:'Zed',a:2,m:'strict',l:'main',topic:'FULLPLAN',at:n+36e5,ts:n,partner:{rid:'other3',n:'Q',a:0,ts:n}});
      db.ref('plans/p_past').set({rid:'other4',n:'Old',a:2,m:'strict',l:'main',topic:'PASTPLAN',at:n-2*36e5,ts:n});}""")
    pg.wait_for_timeout(100)
    t = pg.inner_text("#plans")
    if "Amy" not in t or "FULLPLAN" in t or "PASTPLAN" in t: fail("plans visibility (open / full / past): " + t[:200])
    pg.evaluate("joinPlan('p_open')"); pg.wait_for_timeout(100)
    if pg.evaluate("__store.plans.p_open.partner.rid") != pg.evaluate("rid()"): fail("join plan did not set me as partner")
    pg.evaluate("joinPlan('p_full')")
    if pg.evaluate("__store.plans.p_full.partner.rid") != "other3": fail("full plan was taken over")
    pg.evaluate("joinPlan(Object.keys(__store.plans).find(k=>__store.plans[k].rid==rid()))")
    if pg.evaluate("Object.values(__store.plans).filter(p=>p.rid==rid())[0].partner||null") is not None: fail("joined my own plan")
    pg.evaluate("leavePlan('p_open')"); pg.wait_for_timeout(100)
    if pg.evaluate("!!__store.plans.p_open.partner"): fail("leave plan failed")
    # filter by location hides other people's open plans, not mine
    pg.evaluate("$('f-loc').value='hs';renderPlans()")
    if "Linear algebra" in pg.inner_text("#plans") or "Calculus" not in pg.inner_text("#plans"): fail("plan filters")
    pg.evaluate("$('f-loc').value='all';renderPlans()")
    # my plan with a partner, check-in window open: open check-in creates a plan-bound room
    pg.evaluate("""()=>{const n=Date.now();db.ref('plans/p_mine').set({rid:rid(),n:'Me',a:0,m:'social',l:'main',topic:'Physics',at:n+5*6e4,ts:n,partner:{rid:'pal',n:'Pal',a:1,ts:n}})}""")
    pg.wait_for_timeout(100)
    if "Open check-in" not in pg.inner_text("#plans"): fail("open check-in button missing inside the window")
    if not pg.evaluate("sessionStorage.getItem('pn_p_mine')"): fail("reminder not fired")
    pg.evaluate("openPlanRoom('p_mine')"); pg.wait_for_timeout(200)
    room = pg.evaluate("Object.entries(__store.lobby||{}).map(([k,v])=>({k,plan:v.plan,pp:v.pp,m:v.m,l:v.l}))")
    if len(room) != 1 or room[0]["plan"] != "p_mine" or room[0]["pp"] != "pal" or room[0]["m"] != "social": fail(f"plan room {room}")
    if pg.evaluate("__store.plans.p_mine.room") != room[0]["k"]: fail("plan.room not linked")
    pg.evaluate("closeModal('m-qr')")
    # plan room is hidden from strangers' lobby and from Quick Match, visible to host
    pg.evaluate("""()=>{lobby=[{fbKey:'r9',uid:'zz',rid:'h',ts:Date.now(),n:'HIDDENPLAN',d:'Library',m:'strict',l:'main',a:0,topic:'t',plan:'x',pp:'someoneelse'},{fbKey:'r8',uid:'zz',rid:'h2',ts:Date.now(),n:'FORME',d:'Library',m:'strict',l:'main',a:0,topic:'t',plan:'y',pp:rid()}];renderLobby()}""")
    t = pg.inner_text("#lobby")
    if "HIDDENPLAN" in t or "FORME" not in t: fail("plan rooms in lobby: " + t[:150])
    pg.evaluate("cancelPlan('p_mine')"); pg.wait_for_timeout(100)
    if pg.evaluate("!!__store.plans.p_mine"): fail("cancel plan failed")
    # ---- Pair Quiz ----
    GOOD = json.dumps({"topic":"Heaps","questions":[
        {"q":"Root of a max-heap?","options":["Smallest","Largest","Median","Random"],"answer":"B","explain":"Max-heap keeps the largest on top.","teach":"A heap is a tree where each parent beats its children.","tag":"heap"},
        {"q":"Heapify cost?","options":["O(1)","O(log n)","O(n^2)","O(n!)"],"answer":1,"explain":"One path down."},
        {"q":"Insert cost?","options":["O(log n)","O(n)","O(1)","O(n log n)"],"answer":"O(log n)"}]})
    pq = pg.evaluate("(t)=>[parseQuiz('```json\\n'+t+'\\n```'),parseQuiz('Sure! here:\\n'+t+' hope it helps'),parseQuiz('nope'),parseQuiz('{\"questions\":[]}'),parseQuiz('[{\"q\":\"x\",\"options\":[\"a\",\"a\",\"b\",\"c\"],\"answer\":\"A\"}]'),parseQuiz('[{\"q\":\"x\",\"options\":[\"a\",\"b\",\"c\",\"d\"],\"answer\":4}]'),parseQuiz('[{\"q\":\"x\",\"options\":[\"a\",\"b\",\"c\",\"d\"],\"answer\":\"c)\"}]')]", GOOD)
    if [x.get("qs") and [q["a"] for q in x["qs"]] for x in pq[:2]] != [[1,1,0],[1,1,0]]: fail(f"parseQuiz answers {pq[:2]}")
    if pq[2].get("err") != "qz_err_json" or pq[3].get("err") != "qz_e_none" or pq[4].get("m") != "qz_e_fmt" or pq[5].get("m") != "qz_e_fmt": fail(f"parseQuiz errors {pq[2:6]}")
    if pq[6]["qs"][0]["a"] != 2: fail("answer 'c)' not parsed")
    pg.evaluate("""()=>{S.lastPair={key:'roomQ',role:'host',pk:'a__b',buddy:'Bob',date:iso()};watchPair();show('coach')}""")
    pg.wait_for_timeout(100)
    if pg.is_hidden("#qz-make"): fail("quiz make section should be visible with a recent pair")
    if "Waiting for Bob to send questions" not in pg.inner_text("#qz-info"): fail("waiting-for-buddy text: " + pg.inner_text("#qz-info"))
    pg.fill("#qz-json", GOOD); pg.click("text=Check questions"); pg.wait_for_timeout(100)
    if pg.locator("#qz-prev input[type=radio]").count() != 12: fail("draft should show 3 questions x 4 options")
    pg.evaluate("qzOn(2,false)")      # drop the third question
    pg.fill("#qz-topic", "Heap sort")
    pg.evaluate("qzTeach=true")
    pg.click("text=Send to my buddy"); pg.wait_for_timeout(100)
    if pg.evaluate("!!__store.quiz&&!!__store.quiz.roomQ&&!!__store.quiz.roomQ.r_host"): fail("teach mode must be refused when a question has no mini-lesson")
    pg.evaluate("qzTeach=false"); pg.evaluate("qzSend()"); pg.wait_for_timeout(150)
    rec = pg.evaluate("__store.quiz.roomQ.r_host")
    if len(rec["qs"]) != 2 or rec["mode"] != "same" or rec["topic"] != "Heap sort" or rec["qs"][0]["a"] != 1 or "t" in rec["qs"][0]: fail(f"stored quiz {rec}")
    if "You sent 2 questions" not in pg.inner_text("#qz-info") or not pg.is_hidden("#qz-make"): fail("after sending: " + pg.inner_text("#qz-info"))
    pg.evaluate("qzSend()")           # cannot overwrite sent questions
    if len(pg.evaluate("__store.quiz.roomQ.r_host.qs")) != 2: fail("sent questions were overwritten")
    # buddy sends 3 questions (teach mode); I answer with 2 right, 1 wrong
    pg.evaluate("""()=>db.ref('quiz/roomQ/r_guest').set({n:'Bob',topic:'Organic chem',mode:'teach',ts:Date.now(),qs:[
      {q:'Q-one?',o:['a','b','c','d'],a:0,t:'LESSON-ONE',e:'because one',g:'alkanes'},{q:'Q-two?',o:['a','b','c','d'],a:1,t:'LESSON-TWO'},{q:'Q-three?',o:['a','b','c','d'],a:2,t:'LESSON-THREE',g:'esters'}]})""")
    pg.wait_for_timeout(100)
    tk = pg.inner_text("#qz-take")
    if "Q-one?" not in tk or "LESSON-ONE" not in tk or "Answer" not in tk: fail("test view: " + tk[:150])
    if "because one" in tk: fail("explanation shown before answering")
    pg.evaluate("qzChoose(0,0);qzChoose(1,1)"); pg.evaluate("qzSubmitAns()")
    if pg.evaluate("!!(__store.quiz.roomQ.a_host)"): fail("submitted with an unanswered question")
    pg.evaluate("qzChoose(2,3)"); pg.evaluate("qzSubmitAns()"); pg.wait_for_timeout(200)
    ans = pg.evaluate("__store.quiz.roomQ.a_host")
    if ans["score"] != 67 or ans["picks"] != [0,1,3]: fail(f"answers {ans}")
    cr = pg.evaluate("S.cr.filter(r=>r.via=='quiz')")
    if len(cr) != 1 or cr[0]["score"] != 67 or cr[0]["subject"] != "Organic chem" or cr[0]["mode"] != "teach" or cr[0]["missed"] != ["esters"] or cr[0]["goal"] is not True: fail(f"coach record {cr}")
    if pg.evaluate("__store.pairs.roomQ.r_host.score") != 67: fail("quiz score not shared to the pair view")
    if pg.evaluate("Object.keys(__store.coach[rid()]).includes('q_roomQ_host')") is not True: fail("quiz record not uploaded to coach")
    pg.evaluate("renderCoach();renderCoach()")
    if pg.evaluate("S.cr.filter(r=>r.via=='quiz').length") != 1: fail("quiz record duplicated")
    tk = pg.inner_text("#qz-take")
    if "because one" not in tk or "2/3 (67%)" not in tk or "✅" not in tk or "❌" not in tk: fail("review view: " + tk[:200])
    # buddy answers mine: 1 of 2
    pg.evaluate("""()=>db.ref('quiz/roomQ/a_guest').set({picks:[1,3],score:50,ts:Date.now(),date:iso()})""")
    pg.wait_for_timeout(100)
    if "1/2 (50%)" not in pg.inner_text("#qz-info"): fail("buddy result missing: " + pg.inner_text("#qz-info"))
    # window closes after 2 days; hostile data must not break the page
    pg.evaluate("""()=>{S.lastPair.date=iso(new Date(Date.now()-3*864e5));renderQuiz()}""")
    if "2 days" not in pg.inner_text("#qz-info") or not pg.is_hidden("#qz-make"): fail("quiz should close after 2 days")
    pg.evaluate("""()=>{S.lastPair={key:'roomH',role:'host',pk:'a__b',buddy:'<img src=x onerror=alert(1)>',date:iso()};watchPair();db.ref('quiz/roomH/r_guest').set({n:'x',topic:'<b>T</b>',mode:'same',ts:1,qs:[{q:'<script>1</script>',o:'bad',a:'x'}]})}""")
    pg.wait_for_timeout(100)
    if pg.locator("#qz-take script, #qz-info img").count(): fail("quiz text was not escaped")
    pg.evaluate("S.lastPair=null;watchPair();renderCoach()")
    # lobby: stale rooms hidden, own room can be deleted
    pg.evaluate("""()=>{const n=Date.now();lobby=[{fbKey:'f1',uid:'x',ts:n-4*36e5,n:'OLD',d:'Library',m:'strict',l:'main',a:0,topic:'t'},
      {fbKey:'f2',uid:'y',ts:n-36e5,n:'NEW',d:'Library',m:'strict',l:'main',a:0,topic:'t'},{fbKey:'f3',uid:mySessionId,me:true,ts:n-5*36e5,n:'ME',d:'Library',m:'strict',l:'main',a:0,topic:'t'}];renderLobby()}""")
    t = pg.inner_text("#lobby")
    if "OLD" in t or "NEW" not in t or "Delete my room" not in t: fail("lobby stale filter: " + t[:120])
    pg.evaluate("toggleLang()"); pg.evaluate("show('coach')")
    if "小教練" not in pg.inner_text("#v-coach") and "小教練" not in pg.inner_text("body"): fail("zh not applied on coach view")
    for w in (390, 1280):
        pg.set_viewport_size({"width": w, "height": 900}); pg.evaluate("show('coach')")
        if pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"): fail(f"horizontal overflow at {w}")
    pg.screenshot(path="/tmp/coach_zh.png", full_page=True)
    errs = [e for e in errs if "tailwind" not in e.lower()]
    if errs: fail("page errors: " + "; ".join(errs[:3]))
    b.close()
print("site checks failed:", bad); sys.exit(1 if bad else 0)
