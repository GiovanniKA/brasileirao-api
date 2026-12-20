"""Gera dados/temporada_AAAA.json das temporadas passadas a partir da classificação final (só resultados).

Uso: python scripts/gerar_temporadas.py classificacao_hist.csv
O arquivo de 2026 já existe (tem chances e avaliação do modelo) e não é tocado.
"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

DADOS = Path(__file__).resolve().parent.parent / "dados"
# o CSV vem sem acento; esta é a grafia usada na API (a mesma do arquivo de 2026)
NOMES = {"Atletico-MG": "Atlético-MG", "Sao Paulo": "São Paulo", "America-MG": "América-MG", "America-RN": "América-RN",
         "Atletico-GO": "Atlético-GO", "Avai": "Avaí", "Botafogo-RJ": "Botafogo", "Ceara": "Ceará", "Criciuma": "Criciúma",
         "Cuiaba": "Cuiabá", "Goias": "Goiás", "Gremio": "Grêmio", "Gremio Prudente": "Grêmio Prudente", "Nautico": "Náutico",
         "Parana": "Paraná", "Santo Andre": "Santo André", "Sao Caetano": "São Caetano", "Vitoria": "Vitória",
         "Atletico-PR": "Athletico-PR", "Gremio Barueri": "Grêmio Barueri"}
por_ano = defaultdict(list)
for r in csv.DictReader(open(sys.argv[1], encoding="utf-8")):
    por_ano[int(r["temporada"])].append(r)

for ano, linhas in sorted(por_ano.items()):
    if ano == 2026:
        continue
    linhas.sort(key=lambda r: int(r["posicao"]))
    tabela = [{"posicao": int(r["posicao"]), "clube": NOMES.get(r["clube"], r["clube"]), "pontos": int(r["pontos"]), "vitorias": int(r["vitorias"]),
               "empates": int(r["empates"]), "derrotas": int(r["derrotas"]), "saldoGols": int(r["saldo"])} for r in linhas]
    for l in tabela:
        assert l["pontos"] == 3 * l["vitorias"] + l["empates"], (ano, l)  # o contrato exige; falha se houver pontos perdidos por punição
    (DADOS / f"temporada_{ano}.json").write_text(json.dumps({
        "temporada": ano,
        "fonte": "Classificação final calculada dos placares da Série A. Sem chances nem avaliação do modelo nesta temporada.",
        "rodadas": max(int(r["jogos"]) for r in linhas),
        "tabelaFinal": tabela,
        "chances": {"descricao": "Não calculado para esta temporada.", "series": []},
        "avaliacaoModelo": [],
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(ano, tabela[0]["clube"], len(tabela))
