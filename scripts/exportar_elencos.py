"""Gera dados/elencos.json: jogadores da Série A com valor de mercado e o histórico de valores.

Uso: python scripts/exportar_elencos.py PASTA_DO_TRANSFERMARKT
PASTA tem players.csv.gz, player_valuations.csv.gz de github.com/dcaribou/transfermarkt-datasets (CC0).
Precisa de pandas. Sem data de nascimento nem empresário. Créditos em docs/creditos.md.
"""
import json
import sys
from pathlib import Path

import pandas as pd

pasta = Path(sys.argv[1])
DESTINO = Path(__file__).resolve().parent.parent / "dados" / "elencos.json"
CLUBES = {10010: "Bahia", 1023: "Palmeiras", 10492: "Juventude", 10870: "Fortaleza", 10997: "Remo", 17776: "Chapecoense",
          199: "Corinthians", 2029: "Ceará", 210: "Grêmio", 2125: "Vitória", 221: "Santos", 2462: "Fluminense", 330: "Atlético-MG",
          3876: "Mirassol", 537: "Botafogo", 585: "São Paulo", 609: "Cruzeiro", 614: "Flamengo", 6600: "Internacional",
          679: "Athletico-PR", 776: "Coritiba", 8718: "Sport", 8793: "Bragantino", 978: "Vasco"}

p = pd.read_csv(pasta / "players.csv.gz")
p = p[(p.current_club_domestic_competition_id == "BRA1") & (p.last_season == p.last_season.max()) & p.market_value_in_eur.notna()]
v = pd.read_csv(pasta / "player_valuations.csv.gz")
v = v[v.player_id.isin(p.player_id)].sort_values("date")
historico = {i: [[d, int(x)] for d, x in zip(g.date, g.market_value_in_eur)] for i, g in v.groupby("player_id")}
nulo = lambda x: None if pd.isna(x) else x

DESTINO.write_text(json.dumps([{
    "id": int(r.player_id), "atleta": r.name, "clube": CLUBES[int(r.current_club_id)], "posicao": nulo(r.position), "subPosicao": nulo(r.sub_position),
    "nacionalidade": nulo(r.country_of_citizenship), "pe": nulo(r.foot), "alturaCm": nulo(r.height_in_cm) and int(r.height_in_cm),
    "valorAtual": int(r.market_value_in_eur), "valorMaximo": nulo(r.highest_market_value_in_eur) and int(r.highest_market_value_in_eur),
    "valores": historico.get(r.player_id, [])} for r in p.itertuples()], ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
print(len(p), "jogadores")
