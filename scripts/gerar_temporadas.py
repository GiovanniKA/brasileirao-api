"""Gera dados/temporada_AAAA.json das temporadas passadas a partir da classificação final (só resultados).

Uso: python scripts/gerar_temporadas.py classificacao_hist.csv
Jogos, chances e o que mais já estiver no arquivo são preservados.
"""
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from nomes import NOMES

DADOS = Path(__file__).resolve().parent.parent / "dados"
# Placar de Athletico-PR 5 x 2 Criciúma (27/04/2003) vinha como 4 x 2 no CSV; BeSoccer e a base de jogos registram 5 x 2
SALDO_CORRIGIDO = {(2003, "Athletico-PR"): -5, (2003, "Criciúma"): -12}
# Pontos tirados ou dados pelo STJD (Wikipédia em português, páginas de cada edição): o placar não conta essa história.
# Em 2005 o 2 x 2 de Brasiliense e Vasco virou vitória do Vasco. Santa Cruz (2016) e Sport (2018) perderam 3 pontos por
# atraso de salário meses depois do campeonato, e a tabela publicada não mudou: ficam fora de propósito.
AJUSTES = {2003: {"São Caetano": 3, "Internacional": 2, "Corinthians": 2, "Juventude": 3, "Fluminense": 2, "Ponte Preta": -1, "Paysandu": -8},
           2005: {"Vasco": 2, "Brasiliense": -1},
           2004: {"São Caetano": -24}, 2010: {"Grêmio Prudente": -3}, 2013: {"Flamengo": -4, "Portuguesa": -4}}
por_ano = defaultdict(list)
for r in csv.DictReader(open(sys.argv[1], encoding="utf-8")):
    por_ano[int(r["temporada"])].append(r)

for ano, linhas in sorted(por_ano.items()):
    linhas.sort(key=lambda r: int(r["posicao"]))
    tabela = [{"posicao": int(r["posicao"]), "clube": NOMES.get(r["clube"], r["clube"]), "pontos": int(r["pontos"]), "vitorias": int(r["vitorias"]),
               "empates": int(r["empates"]), "derrotas": int(r["derrotas"]), "saldoGols": SALDO_CORRIGIDO.get((ano, NOMES.get(r["clube"], r["clube"])), int(r["saldo"]))} for r in linhas]
    for l in tabela:
        assert l["pontos"] == 3 * l["vitorias"] + l["empates"], (ano, l)
        l["ajustePontos"] = AJUSTES.get(ano, {}).get(l["clube"], 0)
        l["pontos"] += l["ajustePontos"]
    arq = DADOS / f"temporada_{ano}.json"
    t = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}
    cartoes = Counter((c["clube"], c["cartao"]) for c in t.get("cartoes", []))
    # desempate oficial sem o confronto direto; os cartões decidem o 15º lugar de 2026
    gols = {l["clube"]: sum(j[g] for j in t.get("jogos", []) for lado, g in (("mandante", "golsMandante"), ("visitante", "golsVisitante")) if j[lado] == l["clube"]) for l in tabela}
    tabela.sort(key=lambda l: (-l["pontos"], -l["vitorias"], -l["saldoGols"], -gols[l["clube"]], cartoes[l["clube"], "Vermelho"], cartoes[l["clube"], "Amarelo"]))
    for i, l in enumerate(tabela, 1):
        l["posicao"] = i
    t.update({
        "temporada": ano,
        "fonte": "Classificação final calculada dos placares da Série A, com os pontos ajustados pelo STJD.",
        "rodadas": max(int(r["jogos"]) for r in linhas),
        "tabelaFinal": tabela,
        "chances": t.get("chances") or {"descricao": "Não calculado para esta temporada.", "series": []},
        "avaliacaoModelo": t.get("avaliacaoModelo", []),
    })
    arq.write_text(json.dumps(t, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(ano, tabela[0]["clube"], len(tabela))
