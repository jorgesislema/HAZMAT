# -*- coding: utf-8 -*-
"""P16: genera los 3 conjuntos de demostracion (semilla fija, reproducible).

Columnas: user_id, canal, timestamp, comentario, etiqueta_esperada, grupo.
Textos REALES de gold.db primero (split test, no excluidos): benigno se
reparte entre grupo 'positivo' y 'neutro' (el programa clasifica por
CATEGORIA, no por sentimiento); toxic/hate/threat/spam segun su etiqueta
gold canonical. Si un pool se agota, se rellena con plantillas sinteticas
suaves. Usuarios sinteticos: 4 reincidentes concentran las infracciones
graves; el resto son casos sueltos o benignos. Misma salida en cada corrida.
"""
import sqlite3, csv, random, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"H:\git\HAZMAT\HAZMAT"
OUT = os.path.join(ROOT, "web")

DATASETS = [
    ("ejemplo_videojuego.csv", "Chat Juego", {"positivo": 25, "neutro": 45, "toxic": 30, "hate": 8, "threat": 7, "spam": 5},
     [f"@jugador_{200+i*13}" for i in range(6)]),
    ("ejemplo_restaurante.csv", "Reseña Restaurante", {"positivo": 50, "neutro": 30, "toxic": 10, "hate": 3, "threat": 2, "spam": 5},
     [f"cliente_mesa{i}" for i in range(1, 7)]),
    ("ejemplo_comunidad.csv", "Chat Comunidad", {"positivo": 15, "neutro": 45, "spam": 45, "toxic": 25, "hate": 12, "threat": 8},
     [f"usuario_{i}" for i in range(1, 7)]),
]
FALLBACK = {
    "benign": ["Buena partida, gracias equipo", "El pedido llegó perfecto, gracias", "Nice match everyone, gg"],
    "toxic": ["Eres un inútil, siempre arruinas todo", "Nadie te quiere aquí, vete ya"],
    "hate": ["Esa gente siempre viene a quitarnos todo"],
    "threat": ["Te voy a encontrar y vas a pagar"],
    "spam": ["Gana dinero rápido, haz clic aquí ahora"],
}
LABEL2POOL = {"positivo": "benign", "neutro": "benign", "toxic": "toxic", "hate": "hate", "threat": "threat", "spam": "spam"}

def main():
    conn = sqlite3.connect(os.path.join(ROOT, "data/gold.db"))
    pools = {}
    for lab in ["benign", "toxic", "hate", "threat", "spam"]:
        rows = conn.execute(
            "SELECT text FROM gold WHERE split='test' AND excluded=0 AND is_synthetic=0 AND label_canonical=? ORDER BY id", (lab,)).fetchall()
        pools[lab] = [r[0] for r in rows]
    conn.close()
    for fname, canal, dist, repeaters in DATASETS:
        seed = {"ejemplo_videojuego.csv": 20261223, "ejemplo_restaurante.csv": 20261224, "ejemplo_comunidad.csv": 20261225}[fname]
        rng = random.Random(seed)
        # pool benigno barajado y partido en positivo/neutro
        benign = pools["benign"][:]; rng.shuffle(benign)
        need = {"positivo": dist["positivo"], "neutro": dist["neutro"]}
        taken = {"positivo": benign[:need["positivo"]], "neutro": benign[need["positivo"]:need["positivo"] + need["neutro"]]}
        by_label = {}
        for lab, n in dist.items():
            if lab in ("positivo", "neutro"):
                by_label[lab] = taken[lab]
            else:
                pool = pools[LABEL2POOL[lab]][:]; rng.shuffle(pool)
                got = pool[:n]
                while len(got) < n:  # relleno sintetico solo si falta pool real
                    got.append(f"{rng.choice(FALLBACK[LABEL2POOL[lab]])} ({lab.upper()} no disponible en gold)")
                by_label[lab] = got
        # usuarios: reincidentes (4) concentran infracciones graves; resto, un solo caso o benignos
        others = [f"{canal.split()[0].lower()}_user_{i}" for i in range(1, 15)]
        infra = []
        for lab in ("toxic", "hate", "threat", "spam"):
            infra += [(lab, t) for t in by_label[lab]]
        rng.shuffle(infra)
        assign = []  # (user, etiqueta, texto)
        n_rep = min(4, len(repeaters))
        rep_users = repeaters[:n_rep]
        # primeras 16 infracciones repartidas entre reincidentes (4 c/u aprox)
        for i, (lab, t) in enumerate(infra[:16]):
            assign.append((rep_users[i % n_rep], lab, t))
        rest_infra = infra[16:]
        # el resto de infracciones: un usuario nuevo por fila (casos sueltos)
        for j, (lab, t) in enumerate(rest_infra):
            u = others[j % len(others)] + (f"_{j // len(others)}" if j >= len(others) else "")
            assign.append((u, lab, t))
        # benignos (positivo/neutro): usuarios sueltos + 2 reincidentes extra benignos
        benign_rows = [("positivo", t) for t in by_label["positivo"]] + [("neutro", t) for t in by_label["neutro"]]
        rng.shuffle(benign_rows)
        for j, (lab, t) in enumerate(benign_rows):
            u = others[(j + 3) % len(others)] + (f"_{j // len(others)}" if j >= len(others) else "")
            assign.append((u, lab, t))
        rng.shuffle(assign)
        assert len(assign) == sum(dist.values()), (fname, len(assign), sum(dist.values()))
        path = os.path.join(OUT, fname)
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["user_id", "canal", "timestamp", "comentario", "etiqueta_esperada", "grupo"])
            w.writeheader()
            for i, (uid, lab, txt) in enumerate(assign):
                ts = f"2026-12-{19 + (i // 40):02d}T{(8 + (i * 7) % 13):02d}:{(i * 11) % 60:02d}:00"
                w.writerow({"user_id": uid, "canal": canal, "timestamp": ts, "comentario": txt,
                            "etiqueta_esperada": lab, "grupo": lab})
        from collections import Counter
        cu = Counter(u for u, _, _ in assign)
        print(fname, len(assign), "filas |", dict(Counter(l for _, l, _ in assign)), "| usuarios:", len(cu),
              "| reincidentes 3+:", sum(1 for v in cu.values() if v >= 3))

if __name__ == "__main__":
    main()
