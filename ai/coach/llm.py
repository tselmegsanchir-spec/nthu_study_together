"""LLM access. Real: gpt-oss-120b on Groq through AISuite. Tests: FakeLLM. Key comes from GROQ_API_KEY."""
import json, re, os

MODEL = "groq:openai/gpt-oss-120b"

class GroqLLM:
    def __init__(self, model: str = MODEL):
        import aisuite as ai  # pip install aisuite[groq]
        if not os.environ.get("GROQ_API_KEY"):
            raise RuntimeError("Set GROQ_API_KEY (Colab: Secrets). Never commit it.")
        self.client = ai.Client(); self.model = model
    def chat(self, system: str, user: str, temperature: float = 0.2) -> str:
        r = self.client.chat.completions.create(
            model=self.model, temperature=temperature,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        return r.choices[0].message.content

def parse_json(text: str):
    """Pull the first JSON object out of a model reply (models sometimes add prose or code fences)."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON in reply")
    return json.loads(m.group(0))
