#!/usr/bin/env python3
"""Single source of truth: ai/guide/kb.json. Writes it into index.html between /*KB-START*/ and /*KB-END*/.
Run from the repo root:  python3 scripts/sync_kb.py          (tests/check_site.py fails if the two differ)"""
import json, re, sys
KB = "ai/guide/kb.json"; HTML = "index.html"
def block():
    d = json.load(open(KB, encoding="utf-8"))
    slim = {"actions": d["actions"], "entries": [
        {k: e[k] for k in ("id", "go", "tool", "weak", "q", "kw", "a") if k in e} for e in d["entries"]]}
    return "/*KB-START*/const KB=" + json.dumps(slim, ensure_ascii=False, separators=(",", ":")) + ";/*KB-END*/"
def main():
    s = open(HTML, encoding="utf-8").read()
    pat = re.compile(r"/\*KB-START\*/.*?/\*KB-END\*/", re.S)
    if not pat.search(s): sys.exit("markers /*KB-START*/ ... /*KB-END*/ not found in index.html")
    new = pat.sub(lambda m: block(), s, count=1)
    open(HTML, "w", encoding="utf-8").write(new); print("kb synced:", len(block()), "bytes")
if __name__ == "__main__": main()
