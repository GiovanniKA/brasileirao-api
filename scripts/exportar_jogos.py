"""Acrescenta jogos, gols, cartões, estatísticas por clube e público aos arquivos de dados.

Uso: python scripts/exportar_jogos.py PASTA_DOS_CSV brasileirao.db
Usa full, gols, cartoes, estatisticas-full, boletins, sumulas, arbitragem e arbitros.
PASTA_DOS_CSV tem os arquivos de github.com/adaoduque/Brasileirao_Dataset (CC BY 4.0, veja o README).
O banco só entra com o Elo pré-jogo do modelo. Sem despesas detalhadas nem ingressos por setor.
"""
import csv
import json
import sqlite3
import sys
from pathlib import Path

from nomes import NOMES

DADOS = Path(__file__).resolve().parent.parent / "dados"
pasta = Path(sys.argv[1])
nome = lambda c: NOMES.get(c, c)
# Placares da fonte que outras fontes contradizem (imprensa e site do clube): (ano, mandante, visitante) -> (gols mandante, gols visitante)
CORRECOES = {(2005, "Brasiliense", "Vasco"): (2, 2)}  # a fonte diz 0 x 1; Estadão e NetVasco registram 2 x 2


def ler(arquivo):
    return csv.DictReader((pasta / f"campeonato-brasileiro-{arquivo}.csv").open(encoding="utf-8"))


def num(x, tipo=int):
    return tipo(float(x)) if x not in ("", None) else None


db = sqlite3.connect(sys.argv[2])
elo = {}
for t, d, m, v, em, ev in db.execute(
        "select temporada, data, mandante, visitante, elo_mandante, elo_visitante from elo2 where competicao = 'Série A'"):
    elo.setdefault((t, m, v), []).append((d[:10], em, ev))


def elo_do_jogo(t, d, m, v):
    """O mesmo confronto pode ter data diferente nas duas fontes (jogo remarcado): sem a data, serve se for único."""
    cand = elo.get((t, m, v), [])
    achou = [c for c in cand if c[0] == d] or cand
    if not achou:  # a base do modelo não tem 1 jogo (2021): sai sem Elo
        return None, None
    assert len(achou) == 1, (t, d, m, v)
    return achou[0][1:]


publico = {}
for b in ler("boletins"):
    if b["tipo_boletim"] == "completo" or b["ID"] not in publico:
        publico[b["ID"]] = (num(b["publico_pagante"]), num(b["renda_bruta"], float))

stat = {}
for s in ler("estatisticas-full"):
    stat.setdefault(s["partida_id"], []).append({
        "chutes": num(s["chutes"]), "chutesNoAlvo": num(s["chutes_no_alvo"]), "posse": num(s["posse_de_bola"].rstrip("%")),
        "passes": num(s["passes"]), "faltas": num(s["faltas"]), "impedimentos": num(s["impedimentos"]), "escanteios": num(s["escanteios"])})

sumula = {x["partida_id"]: x for x in ler("sumulas")}
por_ano = {}
temporada_do_jogo = {}
for r in ler("full"):
    d, m, a = r["data"].split("/")
    ano = int(a) - (a == "2021" and int(m) < 3)  # a temporada 2020 terminou em fevereiro de 2021
    temporada_do_jogo[r["ID"]] = ano
    iso = f"{a}-{m}-{d}"
    em, ev = elo_do_jogo(ano, iso, *(r[k].strip() for k in ("mandante", "visitante")))
    est = stat.get(r["ID"])
    pub, renda = publico.get(r["ID"], (None, None))
    sm = sumula.get(r["ID"], {})
    placar = CORRECOES.get((ano, nome(r["mandante"].strip()), nome(r["visitante"].strip())), (int(r["mandante_Placar"]), int(r["visitante_Placar"])))
    por_ano.setdefault(ano, {"jogos": [], "gols": [], "cartoes": [], "arbitragem": []})["jogos"].append({
        "id": int(r["ID"]), "rodada": int(r["rodata"]), "data": iso, "hora": r["hora"] or None,
        "mandante": nome(r["mandante"]), "visitante": nome(r["visitante"]),
        "golsMandante": placar[0], "golsVisitante": placar[1],
        "arbitro": sm.get("arbitro") or None,
        "placarIntervaloMandante": num(sm.get("mandante_placar_intervalo")), "placarIntervaloVisitante": num(sm.get("visitante_placar_intervalo")),
        "arena": r["arena"].strip() or None,
        "tecnicoMandante": r["tecnico_mandante"] or None, "tecnicoVisitante": r["tecnico_visitante"] or None,
        "formacaoMandante": r["formacao_mandante"] or None, "formacaoVisitante": r["formacao_visitante"] or None,
        "eloMandante": em and round(em, 1), "eloVisitante": ev and round(ev, 1),
        "estatMandante": est[0] if est and len(est) == 2 else None, "estatVisitante": est[1] if est and len(est) == 2 else None,
        "publico": pub, "renda": renda})

for arq, chave, campos in (("gols", "gols", {"clube": "clube", "atleta": "atleta", "minuto": "minuto", "tipo": "tipo_de_gol"}),
                           ("cartoes", "cartoes", {"clube": "clube", "atleta": "atleta", "minuto": "minuto", "cartao": "cartao"})):
    for x in ler(arq):
        e = {"jogo": int(x["partida_id"]), **{k: (x[v].strip() or None) for k, v in campos.items()}}
        e["clube"] = nome(e["clube"])
        por_ano[temporada_do_jogo[x["partida_id"]]][chave].append(e)

for x in ler("arbitragem"):
    por_ano[temporada_do_jogo[x["partida_id"]]]["arbitragem"].append({"jogo": int(x["partida_id"]), "funcao": x["grupo_funcao"], "nome": x["nome"]})

arbitros = [{"id": int(x["arbitro_id"]), "nome": x["nome"], "uf": x["uf"] or None, "fifa": x["ja_foi_fifa"] == "sim",
             "jogos": int(x["jogos"]), "jogosComoArbitro": int(x["jogos_arbitro"]),
             "primeiraTemporada": int(x["primeira_temporada"]), "ultimaTemporada": int(x["ultima_temporada"]),
             "amarelos": int(x["amarelos_como_arbitro"]), "vermelhos": int(x["vermelhos_como_arbitro"]),
             "vitoriasMandante": int(x["vitorias_mandante_como_arbitro"]), "empates": int(x["empates_como_arbitro"]),
             "vitoriasVisitante": int(x["vitorias_visitante_como_arbitro"])} for x in ler("arbitros")]
(DADOS / "arbitros.json").write_text(json.dumps(arbitros, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

for ano, extra in por_ano.items():
    arq = DADOS / f"temporada_{ano}.json"
    t = json.loads(arq.read_text(encoding="utf-8"))
    t.update(extra)
    arq.write_text(json.dumps(t, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(ano, {k: len(v) for k, v in extra.items()})
