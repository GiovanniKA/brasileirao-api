"""Gera dados/temporada_AAAA.json das temporadas passadas a partir da classificação final (só resultados).

Uso: python scripts/gerar_temporadas.py classificacao_hist.csv
O arquivo de 2026 já existe (tem chances e avaliação do modelo) e não é tocado.
"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

from nomes import NOMES

DADOS = Path(__file__).resolve().parent.parent / "dados"
# Placar de Athletico-PR 5 x 2 Criciúma (27/04/2003) vinha como 4 x 2 no CSV; BeSoccer e a base de jogos registram 5 x 2
SALDO_CORRIGIDO = {(2003, "Athletico-PR"): -5, (2003, "Criciúma"): -12}
por_ano = defaultdict(list)
for r in csv.DictReader(open(sys.argv[1], encoding="utf-8")):
    por_ano[int(r["temporada"])].append(r)

for ano, linhas in sorted(por_ano.items()):
    if ano == 2026:
        continue
    linhas.sort(key=lambda r: int(r["posicao"]))
    tabela = [{"posicao": int(r["posicao"]), "clube": NOMES.get(r["clube"], r["clube"]), "pontos": int(r["pontos"]), "vitorias": int(r["vitorias"]),
               "empates": int(r["empates"]), "derrotas": int(r["derrotas"]), "saldoGols": SALDO_CORRIGIDO.get((ano, NOMES.get(r["clube"], r["clube"])), int(r["saldo"]))} for r in linhas]
    for l in tabela:
        assert l["pontos"] == 3 * l["vitorias"] + l["empates"], (ano, l)  # o contrato exige; falha se houver pontos perdidos por punição
    arq = DADOS / f"temporada_{ano}.json"
    t = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}  # preserva jogos, gols e cartões já exportados
    t.update({
        "temporada": ano,
        "fonte": "Classificação final calculada dos placares da Série A. Sem chances nem avaliação do modelo nesta temporada.",
        "rodadas": max(int(r["jogos"]) for r in linhas),
        "tabelaFinal": tabela,
        "chances": {"descricao": "Não calculado para esta temporada.", "series": []},
        "avaliacaoModelo": [],
    })
    arq.write_text(json.dumps(t, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(ano, tabela[0]["clube"], len(tabela))
