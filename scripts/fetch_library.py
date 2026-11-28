#!/usr/bin/env python3
"""Fetch live NTHU library headcounts and append to data/library.json.
Public endpoints used by the library's own homepage (www.lib.nthu.edu.tw).
Be polite: one request per place, every 30 minutes. Source: NTHU Library."""
import json, sys, re, time, urllib.request
from datetime import datetime, timezone, timedelta

BASE = "https://libsms.lib.nthu.edu.tw"
PLACES = {  # key: (url, kind, capacity)
    "main": (BASE + "/api/user/M_LibUser/stay", "json", 1365),
    "moon": (BASE + "/API/Nthu24kIn.aspx", "text", 200),
    "hs":   (BASE + "/api/user/libuser/stay", "json", None),
}
OUT = sys.argv[1] if len(sys.argv) > 1 else "data/library.json"
KEEP = 7 * 48  # 7 days of 30-min samples

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "nthu-studybuddy/1.0 (student project)"})
    return urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "replace")

def parse(body, kind):
    if kind == "json":
        v = json.loads(body).get("count")
    else:
        v = body.strip()
    s = str(v).strip()
    return int(s) if re.fullmatch(r"\d+", s) else None  # HTML error page -> None

def main():
    now = datetime.now(timezone.utc)
    sample = {"t": now.isoformat(timespec="minutes")}
    for k, (url, kind, _) in PLACES.items():
        try:
            sample[k] = parse(get(url), kind)
        except Exception as e:
            print("warn", k, e, file=sys.stderr)
            sample[k] = None
    try:
        data = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        data = {}
    hist = data.get("history", [])
    if all(sample.get(k) is None for k in PLACES):
        print("no data this time; keeping previous", file=sys.stderr)
        return 0
    hist.append(sample)
    hist = hist[-KEEP:]
    data = {"updated": sample["t"], "cap": {"main": 1365, "moon": 200},
            "source": "NTHU Library (lib.nthu.edu.tw)", "now": sample, "history": hist}
    json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(sample)
    return 0

if __name__ == "__main__":
    sys.exit(main())
