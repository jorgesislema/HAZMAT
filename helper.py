# -*- coding: utf-8 -*-
"""Ayudante local para la ventana PRUEBA (P12B): Nivel 1 (Lyber) en 127.0.0.1.

La clave de Lyber se lee de .env (en esta carpeta o en el cwd) y NUNCA se
expone al navegador ni a los JSON. El navegador solo habla con este proceso.

Uso:  python helper.py   ->  http://127.0.0.1:8765/health
Endpoints:
  GET  /health    -> {ok, model, budget_usd, spent_usd}
  POST /estimate  {n} -> {estimated_usd, per_row_usd}
  POST /classify  {items:[{id,text}]} -> {results:[{id,categoria,severidad,span,clausula,cost_usd}], spent_usd}
Presupuesto: si el gasto acumulado + estimado supera BUDGET_USD, responde 429.
"""
import json, os, re, threading, time, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST, PORT = "127.0.0.1", 8765
EST_PER_ROW = 8.4e-06  # promedio observado en P10 (0.181827 / 21708)
LOCK = threading.Lock()
SPENT = 0.0
TEL = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "errors": 0, "h429": 0, "latencies": []}

SYSTEM_PROMPT = (
    "Eres un moderador de contenido en un sistema de triage por niveles. Recibes un arreglo de "
    "textos con su id. Para CADA texto devuelve un objeto con:\n"
    "- id: el mismo id de entrada (int)\n"
    "- categoria: una de [threat, hate, sexual, toxic, spam, benign, selfharm, extortion] (string)\n"
    "- severidad: 1..5 (int; 5 = maximo riesgo)\n"
    "- span: el fragmento literal EXACTO del texto (subcadena, no inventado) que mejor justifica "
    "la categoria, o null si es benign\n"
    "- clausula: una frase corta en espanol que describe el riesgo (string)\n"
    "Responde SOLO con un arreglo JSON valido, sin texto adicional, sin markdown.\n"
)

def load_env():
    env = {}
    here = os.path.dirname(os.path.abspath(__file__))
    for p in [os.path.join(here, ".env"), os.path.join(os.getcwd(), ".env")]:
        if os.path.exists(p):
            for line in open(p, encoding="utf-8", errors="ignore"):
                line = line.strip()
                m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)=(.*)$", line)
                if m: env[m.group(1)] = m.group(2).strip()
            break
    return env

ENV = load_env()
API_KEY = ENV.get("LYBER_API_KEY", "")
BASE_URL = ENV.get("LYBER_BASE_URL", "https://api.lyber.ai/v1/chat/completions")
MODEL = ENV.get("LYBER_MODEL", "qwen4-35b-a3b-abliterated")
try: BUDGET = float(ENV.get("BUDGET_USD", "3"))
except Exception: BUDGET = 3.0

CATMAP = {
    "hate_speech": "hate", "identity_hate": "hate", "identity_attack": "hate",
    "offensive": "toxic", "severe_toxic": "toxic", "toxicity": "toxic",
    "sexual_explicit": "sexual", "neither": "benign", "neutral": "benign", "normal": "benign",
    "self_harm": "selfharm", "self-harm": "selfharm", "suicide": "selfharm",
    "sextortion": "extortion", "blackmail": "extortion",
}
def norm_cat(c):
    if not isinstance(c, str): return "benign"
    k = c.strip().lower().replace(" ", "_")
    if k in CATMAP: return CATMAP[k]
    if k in ("threat","hate","sexual","toxic","spam","benign","selfharm","extortion"): return k
    return "benign"

def call_lyber(items):
    lines = [f'{{"id":{i}, "text": {json.dumps(it.get("text",""), ensure_ascii=False)}}}' for i, it in enumerate(items)]
    payload = {"model": MODEL,
               "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": "Analiza estos textos:\n" + "\n".join(lines)}],
               "temperature": 0.0, "max_tokens": 2000, "reasoning_effort": "none"}
    req = urllib.request.Request(BASE_URL, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
                                 method="POST")
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    usage = data.get("usage", {}) or {}
    cost = (usage.get("prompt_tokens", 0) * 0.04 + usage.get("completion_tokens", 0) * 0.15) / 1_000_000.0
    content = data["choices"][0]["message"]["content"]
    m = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", content, re.S)
    if m: content = m.group(1)
    parsed = json.loads(content)
    out = []
    for it in parsed if isinstance(parsed, list) else []:
        out.append({"id": it.get("id"), "categoria": norm_cat(it.get("categoria")),
                    "severidad": it.get("severidad"), "span": it.get("span"), "clausula": it.get("clausula", "")})
    return out, cost, int(usage.get("prompt_tokens", 0) or 0), int(usage.get("completion_tokens", 0) or 0), latency_ms

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_OPTIONS(self):
        self._send(204, {})
    def do_GET(self):
        if self.path.rstrip("/") == "/health":
            self._send(200, {"ok": True, "model": MODEL, "budget_usd": BUDGET, "spent_usd": round(SPENT, 6), "has_key": bool(API_KEY)})
        elif self.path.rstrip("/") == "/telemetry":
            lat = sorted(TEL["latencies"])
            def pct(q): return round(lat[min(len(lat)-1, int(q*len(lat)))], 1) if lat else None
            self._send(200, {"calls": TEL["calls"], "prompt_tokens": TEL["prompt_tokens"],
                             "completion_tokens": TEL["completion_tokens"], "cost_usd": round(SPENT, 6),
                             "spent_usd": round(SPENT, 6), "budget_usd": BUDGET, "model": MODEL,
                             "errors": TEL["errors"], "h429": TEL["h429"],
                             "latency_avg_ms": round(sum(lat)/len(lat), 1) if lat else None,
                             "latency_p95_ms": pct(0.95) if lat else None, "has_key": bool(API_KEY)})
        else:
            self._send(404, {"error": "not found"})
    def do_POST(self):
        global SPENT
        try:
            n = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception as e:
            return self._send(400, {"error": f"bad json: {e}"})
        if self.path.rstrip("/") == "/estimate":
            cnt = int(data.get("n", 0))
            return self._send(200, {"n": cnt, "per_row_usd": EST_PER_ROW, "estimated_usd": round(cnt * EST_PER_ROW, 6), "budget_usd": BUDGET, "spent_usd": round(SPENT, 6)})
        if self.path.rstrip("/") == "/classify":
            items = data.get("items") or []
            if not API_KEY:
                return self._send(503, {"error": "LYBER_API_KEY no configurada en .env"})
            est = len(items) * EST_PER_ROW
            with LOCK:
                if SPENT + est > BUDGET:
                    return self._send(429, {"error": "budget exceeded", "spent_usd": round(SPENT, 6), "budget_usd": BUDGET})
            try:
                results, cost, ptok, ctok, lat_ms = call_lyber(items)
            except urllib.error.HTTPError as e:
                with LOCK:
                    TEL["errors"] += 1
                    if e.code == 429: TEL["h429"] += 1
                return self._send(502, {"error": f"Lyber HTTP {e.code}"})
            except Exception as e:
                with LOCK: TEL["errors"] += 1
                return self._send(502, {"error": f"Lyber error: {str(e)[:160]}"})
            with LOCK:
                SPENT += cost
                TEL["calls"] += 1; TEL["prompt_tokens"] += ptok; TEL["completion_tokens"] += ctok; TEL["latencies"].append(lat_ms)
            # costo por fila aproximado (reparto uniforme del costo del lote)
            per = cost / max(1, len(items))
            for r in results: r["cost_usd"] = round(per, 8)
            return self._send(200, {"results": results, "cost_usd": round(cost, 6), "spent_usd": round(SPENT, 6),
                                    "prompt_tokens": ptok, "completion_tokens": ctok, "latency_ms": lat_ms,
                                    "batch_size": len(items)})
        self._send(404, {"error": "not found"})

if __name__ == "__main__":
    print(f"HAZMAT helper en http://{HOST}:{PORT}  modelo={MODEL} presupuesto=${BUDGET} clave={'si' if API_KEY else 'NO'}")
    ThreadingHTTPServer((HOST, PORT), H).serve_forever()
