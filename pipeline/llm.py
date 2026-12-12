# pipeline/llm.py - one place for LLM calls (server + deep labelling).
#   GENERATOR_MODE=groq   GROQ_API_KEY      (free: console.groq.com)
#   GENERATOR_MODE=openai OPENAI_API_KEY
#   GENERATOR_MODE=anthropic ANTHROPIC_API_KEY
#   GENERATOR_MODE=local  (default) no LLM
import json, os, re
import requests
from dotenv import load_dotenv

load_dotenv()


def mode():
    return os.getenv("GENERATOR_MODE", "local").lower()


def ready():
    m = mode()
    return {"groq": "GROQ_API_KEY", "openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}.get(m) and bool(
        os.getenv({"groq": "GROQ_API_KEY", "openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}[m]))


def complete(prompt, want_json=False, max_tokens=900):
    m = mode()
    if not ready():
        raise RuntimeError("No LLM configured")
    if want_json:
        prompt += "\nReturn only valid JSON."
    if m == "anthropic":
        r = requests.post("https://api.anthropic.com/v1/messages", timeout=90, headers={
            "x-api-key": os.getenv("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5"), "max_tokens": max_tokens,
                  "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status(); text = r.json()["content"][0]["text"]
    else:
        url = {"groq": "https://api.groq.com/openai/v1/chat/completions", "openai": "https://api.openai.com/v1/chat/completions"}[m]
        model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile") if m == "groq" else os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        body = {"model": model, "temperature": 0.1, "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}
        if want_json: body["response_format"] = {"type": "json_object"}
        key = os.getenv("GROQ_API_KEY" if m == "groq" else "OPENAI_API_KEY")
        r = requests.post(url, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=90)
        r.raise_for_status(); text = r.json()["choices"][0]["message"]["content"]
    if not want_json:
        return text
    mt = re.search(r"[\{\[].*[\}\]]", text, re.S)
    return json.loads(mt.group(0)) if mt else {}
