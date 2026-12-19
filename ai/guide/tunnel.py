"""Public HTTPS URL for the Colab server through a cloudflared quick tunnel (no account needed)."""
import re, subprocess, time, os, urllib.request

URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
BIN_URL = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64"

def parse_tunnel_url(text):
    m = URL_RE.search(text or "")
    return m.group(0) if m else None

def ensure_cloudflared(path="/tmp/cloudflared"):
    if not os.path.exists(path):
        urllib.request.urlretrieve(BIN_URL, path)
        os.chmod(path, 0o755)
    return path

def start_tunnel(port, timeout=40, binary=None, cmd=None):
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
            return p, u
    p.terminate()
    raise RuntimeError("no tunnel URL. Last output:\n" + "".join(seen)[-500:])
