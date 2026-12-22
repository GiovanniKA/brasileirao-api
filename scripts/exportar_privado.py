"""Gera a pasta privada (fora do Git) com os dados do FotMob, do Cartola FC e do Transfermarkt.

Uso: python scripts/exportar_privado.py PASTA_PRIVADA brasileirao.db fotmob_jogador_jogo.csv cartola_temporada.csv [--api PASTA]
Os demais arquivos são lidos da pasta do fotmob_jogador_jogo.csv (e de ../raw/fotmob/<ano>/liga.json); o que faltar é pulado.
Esses dados são só para uso pessoal, sem redistribuir: a pasta nunca
entra no repositório nem na imagem Docker. A API a lê só se BRASILEIRAO_DADOS_PRIVADOS apontar para ela.
"""
import argparse
import csv
import json
import sqlite3
from datetime import date
from pathlib import Path

from nomes import NOMES

FOTMOB = {"rodada": int, "data": str, "nome": str, "time": str, "fotmob_rating": float, "minutes_played": float, "goals": float,
          "assists": float, "expected_goals__xg": float, "expected_assists__xa": float, "total_shots": float, "shots_on_target": float,
          "accurate_passes": float, "chances_created": float, "touches": float, "successful_dribbles": float, "tackles": float,
          "interceptions": float, "clearances": float, "duels_won": float, "duels_lost": float, "saves": float}
CARTOLA = {"DS": "desarmes", "FS": "faltasSofridas", "FC": "faltasCometidas", "FD": "defesasDificeis", "FF": "finalizacoesFora",
           "FT": "trave", "DE": "defesas", "PE": "passesErrados", "I": "impedimentos"}
ESTAT = {"posse": "BallPossesion", "xg": "expected_goals", "xgBolaRolando": "expected_goals_open_play", "xgBolaParada": "expected_goals_set_play",
         "xgSemPenalti": "expected_goals_non_penalty", "xgNoAlvo": "expected_goals_on_target", "chutes": "total_shots",
         "chutesNoAlvo": "ShotsOnTarget", "chutesParaFora": "ShotsOffTarget", "chutesBloqueados": "blocked_shots",
         "chutesNaArea": "shots_inside_box", "chutesForaArea": "shots_outside_box", "trave": "shots_woodwork", "grandesChances": "big_chance",
         "grandesChancesPerdidas": "big_chance_missed_title", "toquesAreaRival": "touches_opp_box", "passes": "passes",
         "passesCertos": "accurate_passes", "bolasLongasCertas": "long_balls_accurate", "cruzamentosCertos": "accurate_crosses",
         "escanteios": "corners", "faltas": "fouls", "impedimentos": "Offsides", "desarmes": "matchstats.headers.tackles",
         "interceptacoes": "interceptions", "cortes": "clearances", "defesas": "keeper_saves", "duelosGanhos": "duel_won",
         "duelosAereosGanhos": "aerials_won", "dribles": "dribbles_succeeded", "cartoesAmarelos": "yellow_cards", "cartoesVermelhos": "red_cards"}
# nomes das fontes -> nomes da API (os que já são iguais não entram)
CLUBE = {"Athletico Paranaense": "Athletico-PR", "RB Bragantino": "Bragantino", "Red Bull Bragantino": "Bragantino", "Vasco da Gama": "Vasco",
         "Sport Recife": "Sport", "São Paulo FC": "São Paulo", "Santos FC": "Santos", "SC Internacional": "Internacional",
         "Coritiba FC": "Coritiba", "CR Vasco da Gama": "Vasco", "Atlético Mineiro": "Atlético-MG", "SC Corinthians": "Corinthians",
         "Cruzeiro EC": "Cruzeiro", "SE Palmeiras": "Palmeiras", "Fluminense FC": "Fluminense", "Grêmio FBPA": "Grêmio",
         "Clube do Remo": "Remo", "EC Vitória": "Vitória", "Botafogo FR": "Botafogo", "EC Bahia": "Bahia", "Mirassol FC": "Mirassol",
         "CR Flamengo": "Flamengo",
         "America MG": "América-MG", "Atletico GO": "Atlético-GO", "Atletico MG": "Atlético-MG", "Botafogo RJ": "Botafogo", "Ceara": "Ceará",
         "Criciuma": "Criciúma", "Cuiaba": "Cuiabá", "Goias": "Goiás", "Gremio": "Grêmio", "Sao Paulo": "São Paulo", "Vitoria": "Vitória"}
SIGLA = {"BAH": "Bahia", "BOT": "Botafogo", "CAM": "Atlético-MG", "CAP": "Athletico-PR", "CFC": "Coritiba", "CHA": "Chapecoense",
         "COR": "Corinthians", "CRU": "Cruzeiro", "FLA": "Flamengo", "FLU": "Fluminense", "GRE": "Grêmio", "INT": "Internacional",
         "MIR": "Mirassol", "PAL": "Palmeiras", "RBB": "Bragantino", "REM": "Remo", "SAN": "Santos", "SAO": "São Paulo",
         "VAS": "Vasco", "VIT": "Vitória"}
NOVAS = ("jogosFotmob", "chutes", "posicoesTitulares", "eventos", "statusCartola", "lesionados")


def clube(n):
    return CLUBE.get(n) or NOMES.get(n, n)


def texto(x):
    return None if x in ("", None) else x


def real(x):
    return None if x in ("", None) else float(x.split()[0])  # "176 (69%)" -> 176


def inteiro(x):
    return None if x in ("", None) else int(float(x.split()[0]))


def logico(x):
    return {"True": True, "False": False}.get(x)


def valor(x, tipo):
    return texto(x) if tipo is str else inteiro(x) if tipo is int else real(x)


def ler(caminho: Path) -> list[dict]:
    if not caminho.exists():
        print("sem", caminho.name)
        return []
    with caminho.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def jogos_api(pasta: Path, ano: int) -> dict:
    """(mandante, visitante) é único numa temporada de pontos corridos; a data e o placar só conferem."""
    arquivo = pasta / f"temporada_{ano}.json"
    jogos = json.loads(arquivo.read_text(encoding="utf-8")).get("jogos") or [] if arquivo.exists() else []
    return {(j["mandante"], j["visitante"]): j for j in jogos}


def casar(j: dict, api: dict) -> int | None:
    a = api.get((j["mandante"], j["visitante"]))
    if not a or abs((date.fromisoformat(a["data"]) - date.fromisoformat(j["data"])).days) > 1:
        return None
    return a["id"] if (a["golsMandante"], a["golsVisitante"]) == (j["golsMandante"], j["golsVisitante"]) else None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("pasta", type=Path)
    p.add_argument("db")
    p.add_argument("jogadores_jogo", type=Path)
    p.add_argument("cartola", type=Path)
    p.add_argument("--api", type=Path, default=Path(__file__).resolve().parent.parent / "dados", help="pasta dos temporada_AAAA.json")
    args = p.parse_args()
    proc = args.jogadores_jogo.resolve().parent
    por_ano: dict[int, dict] = {}

    def temporada(ano: int) -> dict:
        return por_ano.setdefault(ano, {k: [] for k in ("jogadoresJogo", "cartola", *NOVAS)})

    jogadores = ler(args.jogadores_jogo)
    for r in jogadores:
        temporada(int(r["temporada"]))["jogadoresJogo"].append({"jogo": int(r["jogo_id"]), **{k: valor(r.get(k), t) for k, t in FOTMOB.items()}})

    nomes = dict(sqlite3.connect(f"file:{args.db}?mode=ro", uri=True).execute("select jogador_id, nome from jogadores"))
    for r in ler(args.cartola):
        temporada(int(r["temporada"]))["cartola"].append(
            {"atleta": nomes.get(int(r["jogador_id"])), "clube": clube(r["clube"]), **{n: real(r[k]) for k, n in CARTOLA.items()}})

    # jogos do FotMob: a lista da liga tem mandante, visitante e placar até dos jogos baixados na versão antiga (sem fotmob_jogos.csv)
    detalhes = {int(r["jogo_id"]): r for r in ler(proc / "fotmob_jogos.csv")}
    ligas: dict[int, dict] = {}
    lados: dict[int, tuple] = {}
    for jogo, ano, rodada in sorted({(int(r["jogo_id"]), int(r["temporada"]), inteiro(r["rodada"])) for r in jogadores}):
        if ano not in ligas:
            arquivo = proc.parent / "raw" / "fotmob" / str(ano) / "liga.json"
            ligas[ano] = {int(m["id"]): m for m in json.loads(arquivo.read_text())} if arquivo.exists() else {}
        m, d = ligas[ano].get(jogo), detalhes.get(jogo, {})
        if m:
            casa, fora, dia, placar = m["home"]["name"], m["away"]["name"], m["status"]["utcTime"][:10], m["status"].get("scoreStr")
        elif d:
            casa, fora, dia, placar = d["casa"], d["fora"], d["data"], d["placar"]
        else:
            print("jogo sem mandante e visitante, fora da lista:", jogo)
            continue
        gols = [int(g) for g in placar.split("-")] if placar else [None, None]
        j = {"jogo": jogo, "jogoApi": None, "rodada": rodada, "data": dia, "mandante": clube(casa), "visitante": clube(fora),
             "golsMandante": gols[0], "golsVisitante": gols[1], "arbitro": texto(d.get("arbitro")), "estadio": texto(d.get("estadio")),
             "cidade": texto(d.get("cidade")), "publico": inteiro(d.get("publico")), "tecnicoMandante": texto(d.get("tecnico_casa")),
             "tecnicoVisitante": texto(d.get("tecnico_fora")), "formacaoMandante": texto(d.get("formacao_casa")),
             "formacaoVisitante": texto(d.get("formacao_fora"))}
        for lado, sufixo in (("estatMandante", "_casa"), ("estatVisitante", "_fora")):
            e = {n: real(d.get(c + sufixo)) for n, c in ESTAT.items()}
            j[lado] = e if any(v is not None for v in e.values()) else None
        temporada(ano)["jogosFotmob"].append(j)
        lados[jogo] = (j["mandante"], j["visitante"])

    for r in ler(proc / "fotmob_chutes.csv"):
        jogo = int(r["jogo_id"])
        time = r["casa"] if r["time_id"] == r["casa_id"] else r["fora"] if r["time_id"] == r["fora_id"] else None
        temporada(int(r["temporada"]))["chutes"].append(
            {"jogo": jogo, "clube": clube(time), "jogadorFm": inteiro(r["jogador_fm"]), "nome": texto(r["nome"]), "minuto": inteiro(r["minuto"]),
             "x": round(float(r["x"]), 2), "y": round(float(r["y"]), 2), "xg": real(r["xg"]), "xgNoAlvo": real(r["xgot"]),
             "resultado": texto(r["tipo"]), "situacao": texto(r["situacao"]), "parte": texto(r["parte"]), "gol": logico(r["gol"]),
             "contra": logico(r["contra"])})
    for r in ler(proc / "fotmob_posicoes.csv"):
        temporada(int(r["temporada"]))["posicoesTitulares"].append(
            {"jogo": int(r["jogo_id"]), "clube": clube(r["time"]), "jogadorFm": inteiro(r["jogador_fm"]), "nome": texto(r["nome"]),
             "formacao": texto(r["formacao"]), "posicaoId": inteiro(r["posicao_id"]), "x": real(r["x"]), "y": real(r["y"])})
    for r in ler(proc / "fotmob_eventos.csv"):
        jogo, casa = int(r["jogo_id"]), logico(r["casa"])
        temporada(int(r["temporada"]))["eventos"].append(
            {"jogo": jogo, "clube": lados[jogo][not casa] if casa is not None and jogo in lados else None, "minuto": inteiro(r["minuto"]),
             "acrescimo": inteiro(r["acrescimo"]), "tipo": r["tipo"], "jogadorFm": inteiro(r["jogador_fm"]), "nome": texto(r["nome"]),
             "saiuFm": inteiro(r["saiu_fm"]), "cartao": texto(r["cartao"]), "motivo": texto(r["motivo"]), "var": texto(r["var"]),
             "golContra": logico(r["contra"]), "lesao": logico(r["lesao"])})
    for r in ler(proc / "cartola_status.csv"):
        temporada(int(r["temporada"]))["statusCartola"].append(
            {"rodada": int(r["rodada"]), "atletaId": int(r["atleta_id"]), "apelido": texto(r["apelido"]),
             "clube": SIGLA.get(r["clube_sigla"], texto(r["clube_sigla"])), "posicaoId": inteiro(r["posicao_id"]), "status": texto(r["status"]),
             "preco": real(r["preco"]), "media": real(r["media"]), "jogos": inteiro(r["jogos"])})
    for r in ler(proc / "lesionados.csv"):
        temporada(int(r["data_coleta"][:4]))["lesionados"].append(
            {"dataColeta": r["data_coleta"], "tmId": int(r["tm_id"]), "jogadorId": inteiro(r.get("jogador_id")), "nome": r["nome"],
             "posicao": texto(r["posicao"]), "clube": clube(texto(r["clube"])), "lesao": texto(r["lesao"]), "ate": texto(r["ate"]),
             "valorEur": real(r["valor_eur"])})

    args.pasta.mkdir(parents=True, exist_ok=True)
    for ano, extra in sorted(por_ano.items()):
        api = jogos_api(args.api, ano)
        for j in extra["jogosFotmob"]:
            j["jogoApi"] = casar(j, api)
        saida = {"temporada": ano, **{k: v for k, v in extra.items() if v or k not in NOVAS}}
        (args.pasta / f"privado_{ano}.json").write_text(json.dumps(saida, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
        casados = sum(j["jogoApi"] is not None for j in extra["jogosFotmob"])
        print(ano, {k: len(v) for k, v in extra.items() if v}, f"casados {casados}/{len(extra['jogosFotmob'])}")


if __name__ == "__main__":
    main()
