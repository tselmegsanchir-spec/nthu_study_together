"""Run the guide server (local or Colab). Usage: python ai/guide/run_server.py [--port 8000] [--fake]
GROQ_API_KEY must be set in the environment (Colab: from Secrets). --fake uses the offline test model."""
import os, sys, argparse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from guide.guide import Guide
from guide.server import make_server

def build_llm(fake=False):
    if fake:
        from tests.fake_llm import FakeLLM
        return FakeLLM()
    from coach.llm import GroqLLM
    return GroqLLM()

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=8000); ap.add_argument("--fake", action="store_true")
    a = ap.parse_args()
    srv = make_server(Guide(build_llm(a.fake)), port=a.port)
    print(f"guide server on http://127.0.0.1:{a.port}  (GET /health, POST /ask)")
    srv.serve_forever()
