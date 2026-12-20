"""Public HTTPS URL for the Colab server through a cloudflared quick tunnel (no account needed)."""
import re, subprocess, time, os, urllib.request

URL_RE = re.compile(r"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com")
BIN_URL = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64"

def parse_tunnel_url(text):
    m = URL_RE.search(text or "")
    return m.group(0) if m else None

def ensure_cloudflared(path="/tmp/cloudflared"):
    if not os.path.exists(path):
        urllib.request.urlretrieve(BIN_URL, path + ".part")     # a half-downloaded file must never look like a finished one
        os.chmod(path + ".part", 0o755)
        os.replace(path + ".part", path)
    return path

def wait_until_reachable(url, seconds):
    """The URL is printed before DNS and the edge are ready: poll /health until it answers."""
    t0 = time.time()
    while time.time() - t0 < seconds:
        try:
            with urllib.request.urlopen(url + "/health", timeout=5) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(1.5)
    return False

def start_tunnel(port, timeout=40, binary=None, cmd=None, ready_check=True):
    """Start cloudflared and return (process, https_url). Raises RuntimeError when no URL appears in time.
    A reader thread keeps draining the output for the whole life of the process (an unread pipe would eventually
    block cloudflared) and the timeout is real even when the process prints nothing."""
    import threading, queue
    if cmd is None:
        binary = binary or ensure_cloudflared()
        cmd = [binary, "tunnel", "--url", f"http://127.0.0.1:{port}", "--no-autoupdate"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    q, seen = queue.Queue(), []
    def pump():
        for line in p.stdout:
            q.put(line)
        q.put(None)
    threading.Thread(target=pump, daemon=True).start()
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            line = q.get(timeout=0.5)
        except queue.Empty:
            continue
        if line is None:
            break
        seen.append(line)
        u = parse_tunnel_url(line)
        if u:
            if ready_check and not wait_until_reachable(u, 20):
                # Colab's own DNS is often slow for a brand-new address; the tunnel itself is fine, so keep it
                print("note: the address was not reachable from inside Colab yet. It usually works from outside within a minute; test it in your browser: " + u + "/health")
            return p, u
    p.terminate()
    try: p.wait(timeout=5)
    except Exception: pass
    raise RuntimeError("no tunnel URL (or it never became reachable). Last output:\n" + "".join(seen)[-500:])
