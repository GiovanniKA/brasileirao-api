"""API de leitura com os resultados derivados do projeto Estatística do Brasileirão."""

from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request

from . import dados
from .modelos import Avaliacao, ChanceNaRodada, Erro, LinhaTabela, SerieChance, TemporadaResumo

app = FastAPI(
    title="Brasileirão em números",
    version="0.1.0",
    description="Tabelas, chances de título e rebaixamento rodada a rodada e avaliação do modelo. "
                "Só dados derivados: nenhuma base bruta de terceiros é servida.",
)


@app.middleware("http")
async def cache_curto(request: Request, call_next):
    resposta = await call_next(request)
    if request.method == "GET" and resposta.status_code == 200 and request.url.path != "/saude":
        resposta.headers["Cache-Control"] = "public, max-age=3600"
    return resposta


def _temporada(ano: int) -> dict:
    t = dados.temporada(ano)
    if t is None:
        raise HTTPException(404, f"Não há dados da temporada {ano}. Disponíveis: {dados.temporadas()}")
    return t


@app.get("/saude")
def saude() -> dict:
    return {"estado": "ok", "temporadas": dados.temporadas()}


@app.get("/temporadas", response_model=list[TemporadaResumo])
def listar_temporadas():
    resumo = []
    for ano in dados.temporadas():
        t = dados.temporada(ano)
        resumo.append(TemporadaResumo(temporada=ano, rodadas=t["rodadas"], campeao=t["tabelaFinal"][0]["clube"], fonte=t["fonte"]))
    return resumo


@app.get("/temporadas/{ano}/tabela", response_model=list[LinhaTabela], responses={404: {"model": Erro}})
def tabela(ano: int, primeiros: int | None = Query(None, ge=1, le=40, description="Só os N primeiros")):
    linhas = _temporada(ano)["tabelaFinal"]
    if primeiros:
        linhas = linhas[:primeiros]
    return [LinhaTabela(**l, jogos=l["vitorias"] + l["empates"] + l["derrotas"]) for l in linhas]


@app.get("/temporadas/{ano}/chances", response_model=list[SerieChance] | list[ChanceNaRodada], responses={404: {"model": Erro}})
def chances(ano: int,
            clube: str | None = Query(None, description="Nome do clube, sem diferenciar maiúsculas"),
            tipo: Literal["titulo", "rebaixamento"] | None = None,
            rodada: int | None = Query(None, ge=0, le=38, description="Se informada, devolve só o valor naquela rodada")):
    series = _temporada(ano)["chances"]["series"]
    series = [s for s in series if (not clube or s["clube"].lower() == clube.lower()) and (not tipo or s["tipo"] == tipo)]
    if rodada is None:
        return [SerieChance(**s) for s in series]
    return [ChanceNaRodada(clube=s["clube"], tipo=s["tipo"], rodada=rodada, chance=s["porRodada"][rodada]) for s in series]


@app.get("/temporadas/{ano}/avaliacao", response_model=list[Avaliacao], responses={404: {"model": Erro}})
def avaliacao(ano: int, versao: Literal["Modelo", "Mercado", "Combinado", "Ingênuo"] | None = None):
    linhas = _temporada(ano)["avaliacaoModelo"]
    return [Avaliacao(**l) for l in linhas if not versao or l["versao"] == versao]
