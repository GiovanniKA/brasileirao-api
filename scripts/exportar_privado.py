"""Gera a pasta privada (fora do Git) com estatística por jogador do FotMob e scouts do Cartola FC.

Uso: python scripts/exportar_privado.py PASTA_PRIVADA brasileirao.db fotmob_jogador_jogo.csv cartola_temporada.csv
FotMob, Cartola FC e Transfermarkt autorizaram a coleta só para uso pessoal, sem redistribuir: a pasta nunca
entra no repositório nem na imagem Docker. A API a lê só se BRASILEIRAO_DADOS_PRIVADOS apontar para ela.
"""
import csv
import json
import sqlite3
import sys
from pathlib import Path

pasta = Path(sys.argv[1])
db = sqlite3.connect(sys.argv[2])

FOTMOB = {"rodada": int, "data": str, "nome": str, "time": str, "fotmob_rating": float, "minutes_played": float, "goals": float,
          "assists": float, "expected_goals__xg": float, "expected_assists__xa": float, "total_shots": float, "shots_on_target": float,
          "accurate_passes": float, "chances_created": float, "touches": float, "successful_dribbles": float, "tackles": float,
          "interceptions": float, "clearances": float, "duels_won": float, "duels_lost": float, "saves": float}
CARTOLA = {"DS": "desarmes", "FS": "faltasSofridas", "FC": "faltasCometidas", "FD": "defesasDificeis", "FF": "finalizacoesFora",
           "FT": "trave", "DE": "defesas", "PE": "passesErrados", "I": "impedimentos"}


def valor(x, tipo):
    return None if x in ("", None) else tipo(x) if tipo is str else tipo(float(x)) if tipo is int else float(x)


por_ano: dict[int, dict] = {}
for r in csv.DictReader(open(sys.argv[3], encoding="utf-8")):
    a = por_ano.setdefault(int(r["temporada"]), {"jogadoresJogo": [], "cartola": []})
    a["jogadoresJogo"].append({"jogo": int(r["jogo_id"]), **{k: valor(r[k], t) for k, t in FOTMOB.items()}})

nomes = dict(db.execute("select jogador_id, nome from jogadores"))
for r in csv.DictReader(open(sys.argv[4], encoding="utf-8")):
    a = por_ano.setdefault(int(r["temporada"]), {"jogadoresJogo": [], "cartola": []})
    a["cartola"].append({"atleta": nomes.get(int(r["jogador_id"])), "clube": r["clube"], **{n: valor(r[k], float) for k, n in CARTOLA.items()}})

pasta.mkdir(parents=True, exist_ok=True)
for ano, extra in sorted(por_ano.items()):
    (pasta / f"privado_{ano}.json").write_text(json.dumps({"temporada": ano, **extra}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(ano, {k: len(v) for k, v in extra.items()})
