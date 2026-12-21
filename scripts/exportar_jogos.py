"""Acrescenta `jogos` (placar, rodada e Elo pré-jogo da Série A) aos arquivos de dados.

Uso: python scripts/exportar_jogos.py caminho/brasileirao.db
Só resultados e o rating do modelo: sem escalação, árbitro, estádio ou odds.
"""
import json
import sqlite3
import sys
from pathlib import Path

from nomes import NOMES

DADOS = Path(__file__).resolve().parent.parent / "dados"
nome = lambda c: NOMES.get(c, c)
db = sqlite3.connect(sys.argv[1])
elo = {}
for t, d, m, v, em, ev in db.execute(
        "select temporada, data, mandante, visitante, elo_mandante, elo_visitante from elo2 where competicao = 'Série A'"):
    elo.setdefault((t, m, v), []).append((d[:10], em, ev))


def elo_do_jogo(t, d, m, v):
    """O mesmo confronto pode ter data diferente nas duas tabelas (jogo remarcado): sem a data, serve se for único."""
    cand = elo.get((t, m, v), [])
    if not cand:  # a base do modelo não tem 1 jogo (2021): sai sem Elo
        return None, None
    achou = [c for c in cand if c[0] == d] or cand
    assert len(achou) == 1, (t, d, m, v)
    return achou[0][1:]

por_ano = {}
for t, r, d, m, v, gm, gv in db.execute(
        "select temporada, rodada, data, mandante, visitante, gols_mandante, gols_visitante from partidas order by temporada, data, partida_id"):
    em, ev = elo_do_jogo(t, d[:10], m, v)  
    por_ano.setdefault(t, []).append({"rodada": r, "data": d[:10], "mandante": nome(m), "visitante": nome(v),
                                      "golsMandante": gm, "golsVisitante": gv, "eloMandante": em and round(em, 1), "eloVisitante": ev and round(ev, 1)})

for ano, jogos in por_ano.items():
    arq = DADOS / f"temporada_{ano}.json"
    t = json.loads(arq.read_text(encoding="utf-8"))
    t["jogos"] = jogos
    arq.write_text(json.dumps(t, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(ano, len(jogos))
