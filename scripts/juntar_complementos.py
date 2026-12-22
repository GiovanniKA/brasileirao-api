"""Junta à pasta dados/ o que os coletores de scripts/coleta/ baixaram.

Uso: python scripts/juntar_complementos.py PASTA_CONTEXTO PASTA_LACUNAS
PASTA_CONTEXTO (contexto.py): clubes.json, estadios.json e clima.json -> dados/clubes.json, dados/estadios.json e os
campos `estadio` e `clima` de cada jogo. PASTA_LACUNAS (wikipedia_extrair.py) -> dados/wikipedia.json, sob CC BY-SA 4.0.
"""
import json
import sys
from pathlib import Path

DADOS = Path(__file__).resolve().parent.parent / "dados"
contexto, lacunas = Path(sys.argv[1]), Path(sys.argv[2])
MOTIVOS = {"Demitido": "demitido", "Despedido": "demitido", "Resignado": "pediu para sair", "Renunciado": "pediu para sair", "Remanejado": "fim da interinidade"}


def ler(caminho: Path):
    return json.loads(caminho.read_text(encoding="utf-8"))


def gravar(nome: str, dados) -> None:
    (DADOS / nome).write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def motivo(m: str | None) -> str | None:
    return "contratado por outro clube" if m and m.startswith("Contratado") else MOTIVOS.get(m)


estadios = ler(contexto / "estadios.json")
gravar("estadios.json", sorted(estadios, key=lambda e: e["nome"]))
gravar("clubes.json", ler(contexto / "clubes.json"))


def estadio(nome: str, ano: int) -> str | None:
    """O mesmo nome pode ser de dois estádios (a Fonte Nova antiga e a nova): `temporadas` diz os anos de cada um."""
    for e in estadios:
        inicio, fim = e.get("temporadas", {}).get(nome, (0, 9999))
        if nome in e["nomes"] and inicio <= ano <= fim:
            return e["id"]
    return None


clima = {c["jogo"]: {k: c[k] for k in ("temperatura", "chuva", "umidade", "vento")} for c in ler(contexto / "clima.json")}

artilheiros, publico, trocas, vagas = ({t["temporada"]: t for t in ler(lacunas / f"{n}.json")} for n in ("artilheiros", "publico", "trocas_tecnico", "classificacao_vagas"))
wikipedia = []
for arquivo in sorted(DADOS.glob("temporada_*.json")):
    t = ler(arquivo)
    ano = t["temporada"]
    for j in t["jogos"]:
        j["estadio"], j["clima"] = estadio(j["arena"], ano), clima.get(j["id"])
    gravar(arquivo.name, t)
    p = publico.get(ano, {})
    wikipedia.append({
        "temporada": ano,
        "fontes": sorted({d[ano]["url"] for d in (artilheiros, publico, trocas, vagas) if ano in d}),
        "artilheiros": [{"atleta": a["atleta"], "clube": a["clube"], "gols": a["gols"]} for a in artilheiros[ano]["lista"]],
        "publicoTotal": p.get("total"), "publicoJogos": p.get("jogos"),
        # 2004 fica sem média por clube: as fontes trocam Grêmio e Paysandu e não fecham com o total
        "publicoPorClube": [{"clube": c["clube"], "media": c["media"]} for c in (p.get("mediaPorClube") or []) if ano != 2004],
        "trocas": [{**{k: c[k] for k in ("clube", "saiu", "entrou")}, "data": c["dataSaida"], "motivo": motivo(c["motivo"])} for c in trocas.get(ano, {}).get("trocas", [])],
        "vagas": [{k: c[k] for k in ("clube", "libertadores", "sulAmericana", "rebaixado")} for c in vagas[ano]["clubes"]],
    })
gravar("wikipedia.json", wikipedia)
