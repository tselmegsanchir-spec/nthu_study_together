import json, os, sys, unittest, threading, urllib.request, urllib.error
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from guide.guide import Guide, NONE_TEXT, numbers
from guide.server import make_server, Limits
from guide.tunnel import parse_tunnel_url
from tests.fake_llm import FakeLLM

GD = os.path.join(os.path.dirname(__file__), "..", "guide")
LIB = {"now": {"main": 321, "moon": 45, "hs": 12}, "cap": {"main": 1365, "moon": 200}, "updated": "2026-12-20T10:00:00+00:00"}

class Boom:
    def chat(self, *a, **k): raise RuntimeError("llm down")

def sets():
    for f in ("test_queries.json", "test_queries_heldout.json", "test_queries_blind.json", "test_queries_blind2.json"):
        yield f, json.load(open(os.path.join(GD, f), encoding="utf-8"))

class Retrieval(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = Guide(FakeLLM(), library_fn=lambda: LIB)
    def test_gold_entry_in_top8(self):
        for f, Q in sets():
            ok = n = 0
            for x in Q:
                if not x["id"]: continue
                n += 1
                ok += x["id"] in [e["id"] for e, _ in self.g.retrieve(x["q"])]
            self.assertGreaterEqual(ok / n, 0.93, f)       # never-tuned blind2: 26/27 measured
    def test_kb_shape(self):
        for e in self.g.entries:
            self.assertTrue(e["go"] is None or e["go"] in self.g.actions)
            for k in ("q", "a"): self.assertTrue(e[k]["en"] and e[k]["zh"])

class Pipeline(unittest.TestCase):
    def setUp(self):
        self.g = Guide(FakeLLM(), library_fn=lambda: LIB)
    def test_normal_answer_comes_from_kb(self):
        r = self.g.answer("How do I check in to a study plan?")
        self.assertEqual(r["source"], "ai"); self.assertIn(r["go"], self.g.actions | {None})
        self.assertTrue(r["answer"])
    def test_chinese_detected(self):
        r = self.g.answer("怎麼簽到？")
        self.assertTrue(any("\u4e00" <= c <= "\u9fff" for c in r["answer"]))
    def test_empty_and_gibberish_make_no_llm_call(self):
        self.g.llm = Boom()
        for q in ("", "   ", "qzxv wlkj", "!!!"):
            r = self.g.answer(q)
            self.assertEqual(r["answer"], NONE_TEXT["en"]); self.assertIsNone(r["go"])
        self.assertEqual(self.g.stats["llm"], 0)
    def test_invented_number_falls_back_to_stored_answer(self):
        r = self.g.answer("how long is the timer ZZNUM")
        self.assertEqual(r["source"], "guide"); self.assertNotIn("9999", r["answer"])
        self.assertEqual(self.g.stats["dropped_numbers"], 1)
    def test_bad_json_falls_back(self):
        r = self.g.answer("how do I check in ZZJSON")
        self.assertEqual(r["source"], "guide"); self.assertTrue(r["answer"])
    def test_llm_exception_falls_back(self):
        self.g.llm = Boom()
        r = self.g.answer("how do I check in")
        self.assertEqual(r["source"], "guide"); self.assertTrue(r["answer"])
    def test_unknown_entry_ids_means_no_answer(self):
        r = self.g.answer("how do I check in ZZIDS")
        self.assertEqual(r["answer"], NONE_TEXT["en"]); self.assertIsNone(r["go"])
    def test_empty_answer_means_no_answer(self):
        r = self.g.answer("how do I check in ZZEMPTY")
        self.assertEqual(r["answer"], NONE_TEXT["en"])
    def test_markup_is_rejected(self):
        r = self.g.answer("how do I check in ZZHTML")
        self.assertNotIn("<", r["answer"]); self.assertEqual(r["source"], "guide")
    def test_critic_rejection_falls_back(self):
        r = self.g.answer("how do I check in ZZCRIT")
        self.assertEqual(r["source"], "guide"); self.assertEqual(self.g.stats["dropped_critic"], 1)
    def test_go_is_never_from_the_model(self):
        for q in ("how do I check in", "find a study partner", "what is the quiz"):
            r = self.g.answer(q)
            self.assertIn(r["go"], self.g.actions | {None})
    def test_long_question_is_cut(self):
        r = self.g.answer("how do I check in " + "x" * 5000)
        self.assertTrue(r["answer"])
    def test_library_numbers_come_from_data_not_llm(self):
        r = self.g.answer("how busy is the library right now")
        self.assertIn("321", r["answer"]) if r["source"] == "guide" else None
        r2 = Guide(Boom(), library_fn=lambda: LIB).answer("how busy is the library right now")
        self.assertIn("321", r2["answer"]); self.assertIn("1365", r2["answer"])
        r3 = Guide(Boom(), library_fn=lambda: None).answer("how busy is the library right now")
        self.assertIn("not available", r3["answer"])
        r4 = Guide(Boom(), library_fn=lambda: LIB).answer("圖書館現在人多嗎")
        self.assertIn("321", r4["answer"])
    def test_numbers_helper(self):
        self.assertEqual(numbers("50/10 and 3 h"), {"50", "10", "3"})

class Http(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = Guide(FakeLLM(), library_fn=lambda: LIB)
        cls.lim = Limits(per_ip=5, window=60, total=1000)
        cls.srv = make_server(cls.g, port=0, origins={"https://ok.example"}, limits=cls.lim)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown()
    def req(self, path="/ask", data=None, method=None, headers=None, raw=None):
        body = raw if raw is not None else (json.dumps(data).encode() if data is not None else None)
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=body, method=method,
                                   headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(r, timeout=5) as resp:
                return resp.status, json.loads(resp.read() or b"{}"), resp.headers
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}"), e.headers
    def setUp(self): self.lim.hits.clear(); self.lim.n = 0
    def test_health(self):
        s, d, _ = self.req("/health"); self.assertEqual((s, d["ok"]), (200, True))
    def test_ask_ok_and_cors(self):
        s, d, h = self.req(data={"q": "how do I check in", "lang": "en"}, headers={"Origin": "https://ok.example"})
        self.assertEqual(s, 200); self.assertEqual(set(d), {"answer", "go", "source"})
        self.assertEqual(h["Access-Control-Allow-Origin"], "https://ok.example")
    def test_other_origin_gets_no_cors_header(self):
        _, _, h = self.req(data={"q": "hello"}, headers={"Origin": "https://evil.example"})
        self.assertIsNone(h["Access-Control-Allow-Origin"])
    def test_preflight(self):
        s, _, h = self.req(method="OPTIONS", headers={"Origin": "https://ok.example", "Access-Control-Request-Method": "POST"})
        self.assertEqual(s, 204); self.assertIn("POST", h["Access-Control-Allow-Methods"])
    def test_bad_inputs(self):
        self.assertEqual(self.req(data={"q": 5})[0], 400)
        self.assertEqual(self.req(raw=b"not json")[0], 400)
        self.assertEqual(self.req(raw=b"[]")[0], 400)
        self.assertEqual(self.req(data={"q": "x" * 3000})[0], 413)
        self.assertEqual(self.req("/nope", data={"q": "a"})[0], 404)
    def test_unicode(self):
        s, d, _ = self.req(data={"q": "怎麼簽到？", "lang": "zh"}); self.assertEqual(s, 200)
        self.assertTrue(any("\u4e00" <= c <= "\u9fff" for c in d["answer"]))
    def test_rate_limit(self):
        codes = [self.req(data={"q": "hello"})[0] for _ in range(7)]
        self.assertEqual(codes[:5], [200] * 5); self.assertEqual(codes[5:], [429, 429])
    def test_global_cap(self):
        self.lim.n = self.lim.total
        self.assertEqual(self.req(data={"q": "hello"})[0], 429)

class Tunnel(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_tunnel_url("INF |  https://quiet-fox-12.trycloudflare.com  |"), "https://quiet-fox-12.trycloudflare.com")
        self.assertIsNone(parse_tunnel_url("https://evil.com/trycloudflare.com"))
        self.assertIsNone(parse_tunnel_url(None))

class TunnelProcess(unittest.TestCase):
    def test_url_found_and_output_keeps_draining(self):
        from guide.tunnel import start_tunnel
        script = "import sys;print('start');print('x https://abc-def.trycloudflare.com y');sys.stdout.flush();[print('log'*50) for _ in range(5000)]"
        p, u = start_tunnel(0, timeout=10, cmd=[sys.executable, "-c", script])
        self.assertEqual(u, "https://abc-def.trycloudflare.com")
        p.wait(timeout=10)                      # would hang if nobody drained the pipe
        self.assertEqual(p.returncode, 0)
    def test_timeout_is_real_when_silent(self):
        import time
        from guide.tunnel import start_tunnel
        t0 = time.time()
        with self.assertRaises(RuntimeError):
            start_tunnel(0, timeout=2, cmd=[sys.executable, "-c", "import time;time.sleep(30)"])
        self.assertLess(time.time() - t0, 6)
    def test_no_url_then_exit(self):
        from guide.tunnel import start_tunnel
        with self.assertRaises(RuntimeError):
            start_tunnel(0, timeout=5, cmd=[sys.executable, "-c", "print('nothing useful')"])

class Limit(unittest.TestCase):
    def test_window(self):
        l = Limits(per_ip=2, window=10, total=100)
        self.assertTrue(l.allow("a", 0)); self.assertTrue(l.allow("a", 1)); self.assertFalse(l.allow("a", 2))
        self.assertTrue(l.allow("a", 11)); self.assertTrue(l.allow("b", 2))

if __name__ == "__main__":
    unittest.main()
