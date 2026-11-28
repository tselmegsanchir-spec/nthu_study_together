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
const ref=p=>({on(e,f){(L[p]=L[p]||[]).push(f);setTimeout(()=>f(snap(p)),0)},off(){delete L[p]},set(v){setv(p,v);return Promise.resolve()},remove(){setv(p,null);return Promise.resolve()},
 once(e,f){f(snap(p));return Promise.resolve(snap(p))},push(v){const k='k'+Math.random().toString(36).slice(2,8);const r=ref(p+'/'+k);r.key=k;if(v!==undefined)setv(p+'/'+k,v);return r},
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
    pg.evaluate("document.querySelector('#v-coach details').open=true")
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
