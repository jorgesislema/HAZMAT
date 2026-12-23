# -*- coding: utf-8 -*-
"""P15: genera web/data/users_demo.json (usuarios SINTÉTICOS de ejemplo).

Crea un mapa message_id -> user_id (~40 usuarios inventados, semilla fija,
reproducible) sobre los items de web/data/review.json. Algunos usuarios
tienen 1 caso; otros 3+ (con mensajes graves, para ejercitar sanctions.json).
Los datos públicos NO traen usuario: el id hazmat:<fuente>:<id> es del
MENSAJE. Todo synthetic_user=true; no son personas reales.
"""
import json, random, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"H:\git\HAZMAT\HAZMAT"
SEED = 20261223

CANALES = ["Chat Juego", "Reseña Restaurante", "Chat Soporte"]
def handles():
    h = []
    for i in range(1, 15): h.append((f"@jugador_{100+i*7}", CANALES[0]))
    for i in range(1, 14): h.append((f"cliente_mesa{i}", CANALES[1]))
    for i in range(1, 14):
        h.append((f"+593 99***{100+i*3}" if i % 2 else f"usuario_soporte_{i}", CANALES[2]))
    return h  # 40 usuarios

def main():
    review = json.load(open(os.path.join(ROOT, "web/data/review.json"), encoding="utf-8"))
    items = review["items"]
    rng = random.Random(SEED)
    users = {}
    for uid, canal in handles():
        users[uid] = {"canal": canal}
    user_ids = list(users.keys())
    # pool ordenado por gravedad desc, confianza asc (casos "juiciosos" primero)
    pool = sorted(items, key=lambda r: (-(r.get("severity") or 0), r.get("confidence") or 0, r["gid"]))
    used = set(); mapping = {}; stamps = {}
    def take(pred, n, user):
        got = 0
        for it in pool:
            if got >= n: break
            if it["id_full"] in used: continue
            if pred(it):
                used.add(it["id_full"]); mapping[it["id_full"]] = user; got += 1
    # 12 usuarios con 3 casos graves (sev>=3 preferente) -> candidatos a veto
    for u in user_ids[:12]:
        take(lambda r: (r.get("severity") or 0) >= 3, 3, u)
    # 12 usuarios con 1 caso leve/moderado (sev 1-3) -> advertencia
    for u in user_ids[12:24]:
        take(lambda r: 1 <= (r.get("severity") or 0) <= 3, 1, u)
    # resto: 1-2 casos aleatorios de lo que quede
    rest = [it for it in pool if it["id_full"] not in used]
    rng.shuffle(rest)
    idx = 0
    for u in user_ids[24:]:
        for _ in range(rng.choice([1, 1, 2])):
            if idx >= len(rest): break
            it = rest[idx]; idx += 1
            used.add(it["id_full"]); mapping[it["id_full"]] = u
    # timestamps sintéticos deterministas por mensaje asignado
    for mid in mapping:
        d = rng.randint(18, 22); hh = rng.randint(8, 22); mm = rng.randint(0, 59)
        stamps[mid] = f"2026-12-{d:02d}T{hh:02d}:{mm:02d}:00"
    out = {
        "meta": {
            "seed": SEED, "synthetic_user": True, "users": len(users), "mapped_messages": len(mapping),
            "note_es": "Usuarios de ejemplo (sintéticos). No son personas reales. El ID hazmat:<fuente>:<id> es del mensaje, no de una persona.",
            "note_en": "Example users (synthetic). Not real people. The hazmat:<source>:<id> ID belongs to the message, not a person.",
            "canales": CANALES,
        },
        "users": users,
        "map": mapping,
        "timestamps": stamps,
    }
    p = os.path.join(ROOT, "web/data/users_demo.json")
    with open(p, "w", encoding="utf-8") as f: json.dump(out, f, ensure_ascii=False, indent=1)
    from collections import Counter
    c = Counter(mapping.values())
    print("users_demo:", len(users), "usuarios,", len(mapping), "mensajes mapeados")
    print("casos por usuario (max):", max(c.values()), "| con 3+:", sum(1 for v in c.values() if v >= 3), "| con 1:", sum(1 for v in c.values() if v == 1))

if __name__ == "__main__":
    main()
