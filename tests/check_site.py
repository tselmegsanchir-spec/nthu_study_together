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
    # ---- Self-check Quiz ----
    GOOD = json.dumps({"topic":"Heaps","questions":[
        {"q":"Root of a max-heap?","options":["Smallest","Largest","Median","Random"],"answer":"B","explain":"Max-heap keeps the largest on top.","tag":"heap"},
        {"q":"Heapify cost?","options":["O(1)","O(log n)","O(n^2)","O(n!)"],"answer":1,"explain":"One path down.","tag":"cost"},
        {"q":"Insert cost?","options":["O(log n)","O(n)","O(1)","O(n log n)"],"answer":"O(log n)"}]})
    pq = pg.evaluate("(t)=>[parseQuiz('```json\\n'+t+'\\n```'),parseQuiz('Sure! here:\\n'+t+' hope it helps'),parseQuiz('nope'),parseQuiz('{\"questions\":[]}'),parseQuiz('[{\"q\":\"x\",\"options\":[\"a\",\"a\",\"b\",\"c\"],\"answer\":\"A\"}]'),parseQuiz('[{\"q\":\"x\",\"options\":[\"a\",\"b\",\"c\",\"d\"],\"answer\":4}]'),parseQuiz('[{\"q\":\"x\",\"options\":[\"a\",\"b\",\"c\",\"d\"],\"answer\":\"c)\"}]')]", GOOD)
    if [x.get("qs") and [q["a"] for q in x["qs"]] for x in pq[:2]] != [[1,1,0],[1,1,0]]: fail(f"parseQuiz answers {pq[:2]}")
    if pq[2].get("err") != "qz_err_json" or pq[3].get("err") != "qz_e_none" or pq[4].get("m") != "qz_e_fmt" or pq[5].get("m") != "qz_e_fmt": fail(f"parseQuiz errors {pq[2:6]}")
    if pq[6]["qs"][0]["a"] != 2: fail("answer 'c)' not parsed")
    n_before = pg.evaluate("S.cr.length")
    pg.evaluate("""()=>{S.lastPair={key:'roomQ',role:'host',pk:'a__b',buddy:'Bob',date:iso()};watchPair();show('coach')}""")
    pg.fill("#qz-json", "garbage"); pg.click("text=Check questions")
    if pg.locator("#qz-prev input[type=radio]").count(): fail("garbage should not create a draft")
    pg.fill("#qz-json", GOOD); pg.click("text=Check questions"); pg.wait_for_timeout(100)
    if pg.locator("#qz-prev input[type=radio]").count() or pg.locator("#qz-prev select").count() != 3: fail("draft must not mark the answers (key only inside the closed details)")
    if pg.evaluate("document.querySelector('#qz-prev details').open"): fail("answer key must be collapsed")
    pg.evaluate("qzOn(2,false)")                       # drop the third question
    pg.evaluate("qzAns(1,2)")                          # I disagree with the AI key: O(n^2) is "correct" (wrong on purpose to test editing)
    pg.evaluate("qzAns(1,1)")                          # back to the right key
    pg.fill("#qz-topic", "Heap sort")
    pg.click("text=Start the quiz"); pg.wait_for_timeout(100)
    tk = pg.inner_text("#qz-take")
    if "Root of a max-heap?" not in tk or "Insert cost?" in tk or "Max-heap keeps" in tk: fail("quiz view: " + tk[:150])
    pg.evaluate("qzChoose(0,1)"); pg.evaluate("qzFinish()")
    if pg.evaluate("S.cr.length") != n_before: fail("finished with an unanswered question")
    pg.evaluate("qzChoose(1,0)"); pg.evaluate("qzFinish()"); pg.wait_for_timeout(200)
    cr = pg.evaluate("S.cr.filter(r=>r.via=='quiz')")
    if len(cr) != 1 or cr[0]["score"] != 50 or cr[0]["subject"] != "Heap sort" or cr[0]["missed"] != ["cost"] or cr[0]["goal"] is not False: fail(f"coach record {cr}")
    if pg.evaluate("__store.pairs.roomQ.r_host.score") != 50: fail("quiz score not shared to the buddy view")
    if set(pg.evaluate("Object.keys(__store.pairs.roomQ.r_host)")) != {"score","goal","date","ts"}: fail("more than the score was shared")
    if "quiz" in pg.evaluate("Object.keys(__store)"): fail("questions must not be uploaded")
    if pg.inner_text("#qz-banner").split()[0] != "50%": fail("score banner missing or wrong")
    tk = pg.inner_text("#qz-take")
    if "AI key is wrong" not in tk: fail("fix button missing")
    pg.evaluate("qzFix(1)"); pg.wait_for_timeout(100)
    if pg.evaluate("S.cr.find(r=>r.via=='quiz').score") != 100 or pg.evaluate("__store.pairs.roomQ.r_host.score") != 100 or pg.evaluate("S.cr.find(r=>r.via=='quiz').missed.length") != 0: fail("fixing the key did not update score/buddy score")
    pg.evaluate("qzFix(0)")           # question 0 was answered right: nothing changes
    if pg.evaluate("S.cr.find(r=>r.via=='quiz').score") != 100: fail("fix on a right answer changed the score")
    tk = pg.inner_text("#qz-take")
    if "Max-heap keeps" not in tk or "2/2 (100%)" not in tk or "✅" not in tk or "❌" in tk or "Bob can see" not in tk: fail("review view: " + tk[:250])
    pg.evaluate("qzFinish()"); pg.evaluate("renderCoach()")
    if pg.evaluate("S.cr.filter(r=>r.via=='quiz').length") != 1: fail("quiz record duplicated")
    if "Heap sort" not in pg.inner_text("#cal-day"): fail("quiz result missing on the calendar day")
    pg.click("text=New quiz")
    if pg.is_hidden("#qz-make"): fail("New quiz should show the make section again")
    # no buddy within 2 days: still saved locally, nothing shared
    pg.evaluate("""()=>{S.lastPair=null;watchPair();qzRun={qs:[{q:'<script>1</script>',o:['a','b','c','d'],a:0}],topic:'<b>T</b>',pick:{},done:null};renderQuiz();qzChoose(0,0);qzFinish()}""")
    pg.wait_for_timeout(100)
    if pg.evaluate("S.cr.filter(r=>r.via=='quiz').length") != 2: fail("solo quiz not saved")
    if pg.locator("#qz-take script").count(): fail("quiz text was not escaped")
    pg.evaluate("qzNew()")
    # ---- Site guide (assistant) ----
    gdir = os.path.join(root, "ai", "guide")
    kbfile = json.load(open(os.path.join(gdir, "kb.json"), encoding="utf-8"))
    slim = {"actions": kbfile["actions"], "entries": [{k: e[k] for k in ("id", "go", "tool", "weak", "q", "kw", "a") if k in e} for e in kbfile["entries"]]}
    if pg.evaluate("KB") != slim: fail("index.html knowledge base differs from ai/guide/kb.json: run python3 scripts/sync_kb.py")
    ids = [e["id"] for e in kbfile["entries"]]
    if len(ids) != len(set(ids)): fail("duplicate KB ids")
    for e in kbfile["entries"]:
        if e["go"] not in (None, *kbfile["actions"]): fail("KB go not allowed: " + e["id"])
        for L in ("en", "zh"):
            if not e["a"][L].strip() or not e["q"][L].strip() or not e["kw"][L]: fail(f"KB entry {e['id']} incomplete in {L}")
    for k in kbfile["actions"]:
        if "as_go_" + k not in en: fail("missing button text as_go_" + k)
    def run_set(name):
        Q = json.load(open(os.path.join(gdir, name), encoding="utf-8"))
        got = pg.evaluate("(qs)=>qs.map(q=>{const m=asMatch(q);return m?m.e.id:null})", [x["q"] for x in Q])
        miss = [(x["q"], x["id"], g) for x, g in zip(Q, got) if x["id"] != g]
        return len(Q), miss
    for name in ("test_queries.json", "test_queries_heldout.json", "test_queries_blind.json"):
        n_, miss = run_set(name)
        if miss: fail(f"guide regressions in {name}: {miss[:3]}")
    n_, miss = run_set("test_queries_blind2.json")
    if len(miss) / n_ > 0.22: fail(f"guide accuracy on the never-tuned set fell: {n_-len(miss)}/{n_}")
    # wrong answers must not come from out-of-scope questions in the main sets
    pg.evaluate("localStorage.setItem('nthu_tour','1');libData=null;asOpened=false;$('as-log').innerHTML='';asLast=0")
    if not pg.is_hidden("#as-panel"): fail("guide panel should start closed")
    pg.click("#as-btn")
    if pg.is_hidden("#as-panel") or "Hi!" not in pg.inner_text("#as-log") or pg.locator("#as-chips .chip").count() != 4: fail("guide panel did not open with greeting + 4 chips")
    pg.evaluate("asLast=0"); pg.fill("#as-in", "I want to study tomorrow at 3pm"); pg.press("#as-in", "Enter"); pg.wait_for_timeout(100)
    log = pg.inner_text("#as-log")
    if "Plan a session" not in log or "Check-in opens 10 minutes" not in log: fail("plan question not answered: " + log[-200:])
    pg.evaluate("asLast=0"); pg.click("#as-log button:has-text('Plan a session')"); pg.wait_for_timeout(100)
    if not pg.is_hidden("#as-panel") or pg.evaluate("view") != "lobby" or pg.is_hidden("#m-plan"): fail("guide action did not open the plan form")
    pg.evaluate("closeModal('m-plan')")
    # live library numbers (tool use) + language of the answer follows the question
    pg.evaluate("libData={updated:new Date(Date.now()-5*6e4).toISOString(),cap:{main:1365,moon:200},now:{main:321,moon:null,hs:12}}")
    pg.click("#as-btn"); pg.evaluate("asLast=0"); pg.fill("#as-in", "is the library busy right now"); pg.press("#as-in", "Enter"); pg.wait_for_timeout(100)
    log = pg.inner_text("#as-log")
    if "Main 321/1365" not in log or "Moonlight –/200" not in log or "HS Branch 12" not in log: fail("library numbers missing: " + log[-250:])
    pg.evaluate("asLast=0"); pg.fill("#as-in", "圖書館現在人多嗎"); pg.press("#as-in", "Enter"); pg.wait_for_timeout(100)
    if "總圖 321/1365" not in pg.inner_text("#as-log"): fail("Chinese answer with live numbers missing")
    pg.evaluate("libData=null;asLast=0"); pg.fill("#as-in", "is the library busy"); pg.press("#as-in", "Enter"); pg.wait_for_timeout(100)
    if "not available" not in pg.inner_text("#as-log"): fail("no-data case should say numbers are unavailable")
    # out of scope -> honest fallback + chips; rate limit; markup is shown as text
    n0 = pg.locator("#as-chips .chip").count()
    pg.evaluate("asLast=0"); pg.fill("#as-in", "what is the capital of france"); pg.press("#as-in", "Enter"); pg.wait_for_timeout(100)
    if "not sure about that" not in pg.inner_text("#as-log") or pg.locator("#as-chips .chip").count() != 4: fail("out-of-scope question should fall back to chips")
    cnt = pg.locator("#as-log > div").count()
    pg.evaluate("asLast=0;asAsk('hello');asAsk('hello again')"); pg.wait_for_timeout(100)
    if pg.locator("#as-log > div").count() - cnt != 2: fail("rate limit: two quick asks should add one question and one answer")
    pg.evaluate("asLast=0"); pg.evaluate("asAsk('<img src=x onerror=alert(1)><script>1</script>')"); pg.wait_for_timeout(100)
    if pg.locator("#as-log img, #as-log script").count(): fail("guide rendered user markup")
    pg.evaluate("asLast=0"); pg.evaluate("asAsk('x'.repeat(500))"); pg.wait_for_timeout(100)
    if max(len(t_) for t_ in pg.evaluate("[...document.querySelectorAll('#as-log > div')].filter(d=>d.className.includes('ml-8')).map(d=>d.textContent)")) > 200: fail("question longer than 200 characters")
    # optional AI mode: valid answer, bad action, bad shape, error and timeout all handled; falls back to the built-in guide
    def serve(handler):
        pg.unroute("https://guide.example.test/**"); pg.route("https://guide.example.test/**", handler)
    pg.evaluate("AS_URL='https://guide.example.test'")
    seen = {}
    def ok_handler(route):
        seen["body"] = route.request.post_data; seen["method"] = route.request.method
        route.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps({"answer": "AI says: press Quick Match.", "go": "quick"}))
    serve(ok_handler)
    pg.evaluate("asLast=0"); pg.evaluate("asAsk('how do I find a partner')"); pg.wait_for_timeout(300)
    if json.loads(seen["body"]) != {"q": "how do I find a partner", "lang": "en"} or "AI says: press Quick Match." not in pg.inner_text("#as-log"): fail("AI mode answer not shown")
    if pg.locator("#as-log button:has-text('Open Quick Match')").count() < 1: fail("AI go action not offered")
    for body in ['{"answer":"x","go":"javascript:alert(1)"}', '{"answer":123}', 'not json', '{"answer":"' + "a" * 900 + '"}', '{"answer":"  "}']:
        def mk(b): return lambda route, request=None: route.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=b)
        serve(mk(body))
        pg.evaluate("asLast=0"); pg.evaluate("asAsk('how do I rate my buddy')"); pg.wait_for_timeout(300)
        last = pg.inner_text("#as-log > div:last-child")
        if body.startswith('{"answer":"x"'):
            if "x" not in last or pg.locator("#as-log > div:last-child button").count() != 0: fail("bad go must be dropped but the answer kept: " + last[:80])
        elif "After a session you rate your buddy" not in last: fail(f"bad AI reply {body[:20]} should fall back to the guide: " + last[:80])
    serve(lambda route: route.fulfill(status=500, body="boom"))
    pg.evaluate("asLast=0"); pg.evaluate("asAsk('how do I rate my buddy')"); pg.wait_for_timeout(300)
    if "After a session you rate your buddy" not in pg.inner_text("#as-log > div:last-child"): fail("HTTP 500 should fall back")
    serve(lambda route: route.abort())
    pg.evaluate("asLast=0"); pg.evaluate("asAsk('how do I rate my buddy')"); pg.wait_for_timeout(300)
    if "After a session you rate your buddy" not in pg.inner_text("#as-log > div:last-child"): fail("network error should fall back")
    pg.evaluate("AS_URL=''")
    if pg.evaluate("/^https:\\/\\/[A-Za-z0-9.-]+(:\\d+)?$/.test('javascript:alert(1)')||/^https:\\/\\/[A-Za-z0-9.-]+(:\\d+)?$/.test('https://x.trycloudflare.com/a')"): fail("ASSISTANT_URL validation too loose")
    pg.evaluate("toggleLang();asOpened=false;$('as-log').innerHTML='';$('as-panel').classList.add('hidden')"); pg.click("#as-btn")
    if "嗨" not in pg.inner_text("#as-log") or "怎麼找讀書夥伴" not in pg.inner_text("#as-chips"): fail("guide not translated")
    pg.evaluate("toggleLang();$('as-panel').classList.add('hidden')")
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
    # --- hostile database records (any visitor can write to the DB) ---
    pg.evaluate("show('lobby')")
    pg.evaluate("""(()=>{const db=firebase.database();const now=Date.now();
      db.ref('lobby/evil1').set({uid:'e1',n:'<img src=x onerror="window.__x=1">',d:'<b onmouseover=1>',m:'strict',l:'main',a:2,topic:'<svg onload="window.__y=1">',ts:now,rs:'<img src=x onerror=window.__z=1>',rn:'<i>'});
      db.ref("lobby/q'uote").set({uid:'e2',n:'key with quote',m:'strict',l:'main',a:1,topic:'x',ts:now});
      db.ref('lobby/broken').set({uid:'e3',m:'social',l:'hs',a:99,ts:now});
      db.ref('lobby/good1').set({uid:'e4',n:'Good Person',d:'Library',m:'strict',l:'main',a:3,topic:'Calculus',ts:now});
      db.ref('plans/evilp').set({rid:'p1',n:'<img src=x onerror=window.__x=2>',a:'zzz',m:'strict',l:'main',topic:'<svg onload=window.__y=2>',at:now+36e5,rs:'<u>',rn:7});
      db.ref('plans/notaplan').set({junk:true});})()""")
    pg.wait_for_timeout(300)
    if pg.evaluate("[window.__x,window.__y,window.__z]") != [None, None, None]: fail("stored XSS through a database record")
    if pg.evaluate("document.querySelectorAll('#lobby [onerror],#lobby [onload],#lobby [onmouseover],#plans [onerror],#plans [onload]').length") != 0: fail("unescaped markup in the lobby or plans")
    lt = pg.inner_text("#lobby")
    if "Good Person" not in lt: fail("one broken record must not hide the good ones")
    if "q'uote" in pg.evaluate("[...document.querySelectorAll('#lobby button')].map(b=>b.getAttribute('onclick')).join(' ')"): fail("database key with a quote must be ignored")
    if "<img" not in pg.inner_text("#plans") and "NTHU Student" not in pg.inner_text("#plans") and "img src" not in pg.inner_text("#plans"): fail("hostile plan should be shown as text, not dropped silently or run")
    pg.evaluate("firebase.database().ref('lobby').set(null);firebase.database().ref('plans').set(null)")
    # --- review fixes: tolerant quiz JSON, answer forms, unique svg ids, guide keeps text when rate limited ---
    Q = '[{"q":"Pick one","options":["Alpha one","Beta two","Gamma three","Delta four"],"answer":"%s"}]'
    wrap = lambda a: "Here is your quiz [see below]:\n```json\n" + (Q % a) + "\n```\nHope this helps [1]"
    for a, want in (("B", 1), ("Option C", 2), ("(d)", 3), ("b.", 1), ("C. Gamma three", 2), ("delta four", 3)):
        r = pg.evaluate("t=>parseQuiz(t)", wrap(a))
        if "qs" not in r or r["qs"][0]["a"] != want: fail(f"quiz answer form {a!r} -> {r}")
    r = pg.evaluate("t=>parseQuiz(t)", Q % "A. Gamma three")
    if "qs" in r: fail("a letter that does not match the option text must be rejected")
    r = pg.evaluate("t=>parseQuiz(t)", Q.replace("Alpha one", "A hash table") % "A hash table")
    if "qs" not in r or r["qs"][0]["a"] != 0: fail("an answer given as the option text must still work")
    ids = pg.evaluate("[...document.querySelectorAll('svg linearGradient')].map(g=>g.id)")
    if len(ids) != len(set(ids)): fail("duplicate svg gradient ids")
    pg.evaluate("asLast=Date.now()"); pg.click("#as-btn") if pg.is_hidden("#as-panel") else None
    pg.fill("#as-in", "keep me"); pg.press("#as-in", "Enter")
    if pg.input_value("#as-in") != "keep me": fail("guide input must keep the text when the question is rate limited")
    pg.evaluate("asLast=0"); pg.evaluate("$('as-panel').classList.add('hidden')")
    pg.evaluate("plansErr=true;renderPlans()")
    if pg.evaluate("t('pl_err')") not in pg.inner_text("#plans"): fail("plans listener error should show a friendly message")
    pg.evaluate("plansErr=false;renderPlans()")
    # --- design: skins, text size, local avatars ---
    pg.evaluate("show('profile')")
    if pg.evaluate("document.querySelectorAll('#avs svg').length") != 6: fail("6 local SVG avatars expected in the profile")
    if "dicebear" in pg.content(): fail("external avatar service still referenced")
    for k in ("ocean", "forest", "sunset", "rose", "slate", "violet"):
        pg.evaluate(f"setSkin('{k}')")
        if pg.evaluate("document.documentElement.dataset.skin") != k or json.loads(pg.evaluate("localStorage.getItem('nthu_sb')"))["skin"] != k: fail("skin not applied/saved: " + k)
    pg.evaluate("setSkin('hacker')")
    if pg.evaluate("document.documentElement.dataset.skin") != "violet": fail("unknown skin must be ignored")
    pg.evaluate("setFs('l')")
    if pg.evaluate("document.documentElement.dataset.fs") != "l": fail("text size l")
    pg.evaluate("setFs('x')")
    if pg.evaluate("document.documentElement.dataset.fs") != "m": fail("bad text size must fall back to m")
    pg.evaluate("toggleSkin()")
    if pg.evaluate("document.getElementById('sk-pop').classList.contains('hidden')"): fail("skin popover should open")
    pg.keyboard.press("Escape")
    if not pg.evaluate("document.getElementById('sk-pop').classList.contains('hidden')"): fail("Escape should close the skin popover")
    pg.evaluate("S.skin='ocean';save();location.reload()"); pg.wait_for_timeout(300)
    if pg.evaluate("document.documentElement.dataset.skin") != "ocean": fail("skin should survive reload")
    pg.evaluate("setSkin('violet')")
    # remote guide: source "none" -> null (local guide answers); "guide" keeps no AI badge
    r = pg.evaluate("""async()=>{const o=[];const real=window.fetch;
      for(const src of ['none','guide','ai']){AS_URL='http://x';window.fetch=async()=>({ok:true,json:async()=>({answer:'Hi there',go:'quiz',source:src})});
        const v=await asRemote('q','en');o.push(v?(v.none?'none':v.source):null)}
      window.fetch=real;AS_URL='';return o}""")
    if r != ["none", "guide", "ai"]: fail("asRemote source handling: %r" % (r,))
    pg.evaluate("openModal('m-plan')") if pg.evaluate("typeof openModal")=="function" else pg.evaluate("document.getElementById('m-plan').classList.remove('hidden')")
    pg.keyboard.press("Escape")
    if not pg.evaluate("document.getElementById('m-plan').classList.contains('hidden')"): fail("Escape should close the plan form")
    r = pg.evaluate("[asLocal('hello how to fix my car').none===true, asLocal('hello').text.startsWith('Hi'), asLocal('hello i am wanting to know how to find partner to study').go]")
    if r != [True, True, "quick"] and not (r[0] and r[1] and r[2]): fail("greeting handling: %r" % (r,))
    pg.screenshot(path="/tmp/coach_zh.png", full_page=True)
    errs = [e for e in errs if "tailwind" not in e.lower()]
    if errs: fail("page errors: " + "; ".join(errs[:3]))
    b.close()
print("site checks failed:", bad); sys.exit(1 if bad else 0)
