"""Acrescenta escalações (2024 a 2026) e scouts do Cartola FC por temporada (2014 a 2025) aos arquivos de dados.

Uso: python scripts/exportar_complementos.py escalacoes.parquet cartola_temporada.csv brasileirao.db
Precisa de pandas e pyarrow. Créditos em docs/creditos.md. O Cartola de 2026 vem direto da API da Globo, que não
permite redistribuir, e por isso não entra.
"""
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd

from nomes import NOMES

DADOS = Path(__file__).resolve().parent.parent / "dados"
nome = lambda c: NOMES.get(c, c)
ANO_MAX_CARTOLA = 2025
CARTOLA = {"DS": "desarmes", "FS": "faltasSofridas", "FC": "faltasCometidas", "FD": "defesasDificeis", "FF": "finalizacoesFora",
           "FT": "trave", "DE": "defesas", "PE": "passesErrados", "I": "impedimentos"}

arquivos = {ano: json.loads((DADOS / f"temporada_{ano}.json").read_text(encoding="utf-8")) for ano in range(2003, 2027)}

# escalações: o jogo é achado pela partida do Sofascore (temporada e clubes), pois um clube pode ter 2 jogos na mesma rodada e as datas das fontes divergem
por_confronto = {(ano, j["mandante"], j["visitante"]): j["id"] for ano, t in arquivos.items() for j in t["jogos"]}  # cada par joga uma vez em casa por temporada
partidas = pd.read_parquet(Path(sys.argv[1]).with_name("partidas.parquet"))
jogo_da_partida = {r.partida_id: por_confronto[(r.temporada, nome(r.mandante), nome(r.visitante))] for r in partidas.itertuples()
                   if r.temporada >= 2024}  # KeyError se um confronto não casar: falha alto
esc = pd.read_parquet(sys.argv[1])
for ano, g in esc.groupby("temporada"):
    linhas, vistos = [], set()
    for r in g.itertuples():
        jogo = jogo_da_partida[r.partida_id]
        if (jogo, nome(r.clube), r.atleta) in vistos:  # a fonte repete o time com e sem acento ("Criciuma", "Criciúma")
            continue
        vistos.add((jogo, nome(r.clube), r.atleta))
        linhas.append({"jogo": jogo, "clube": nome(r.clube), "atleta": r.atleta, "numero": None if pd.isna(r.num_camisa) else str(r.num_camisa),
                       "posicao": None if pd.isna(r.posicao) else r.posicao, "titular": bool(r.titular)})
    arquivos[ano]["escalacoes"] = linhas

nomes_db = dict(sqlite3.connect(sys.argv[3]).execute("select jogador_id, nome from jogadores"))
cart = pd.read_csv(sys.argv[2])
for ano, g in cart[cart.temporada <= ANO_MAX_CARTOLA].groupby("temporada"):
    arquivos[ano]["cartola"] = [{"atleta": nomes_db.get(int(r.jogador_id)), "clube": nome(r.clube),
                                 **{n: None if pd.isna(getattr(r, k)) else float(getattr(r, k)) for k, n in CARTOLA.items()}}
                                for r in g.itertuples()]

for ano, t in arquivos.items():
    (DADOS / f"temporada_{ano}.json").write_text(json.dumps(t, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    print(ano, len(t.get("escalacoes", [])), len(t.get("cartola", [])))
