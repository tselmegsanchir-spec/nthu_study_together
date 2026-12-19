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

def start_tunnel(port, timeout=40, binary=None):
    """Start cloudflared and return (process, https_url). Raises RuntimeError when no URL appears in time."""
    binary = binary or ensure_cloudflared()
    p = subprocess.Popen([binary, "tunnel", "--url", f"http://127.0.0.1:{port}", "--no-autoupdate"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    t0, seen = time.time(), ""
    while time.time() - t0 < timeout:
        line = p.stdout.readline()
        if not line:
            if p.poll() is not None:
                break
            continue
        seen += line
        u = parse_tunnel_url(line)
        if u:
            return p, u
    p.terminate()
    raise RuntimeError("no tunnel URL. Last output:\n" + seen[-500:])
