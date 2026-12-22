"""API de leitura com os resultados derivados do projeto Estatística do Brasileirão."""

from contextlib import asynccontextmanager
from typing import Literal

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from . import dados
from .modelos import (Artilheiro, Jogador, PaginaArbitros, PaginaElencos, Avaliacao, ChanceNaRodada, ClubeHistorico, ClubeResumo, ClubeTemporada, Erro, JogoCompleto,
                      LinhaRodada, LinhaTabela, PaginaCartoes, PaginaEscalacoes, PaginaScoutsTemporada, PaginaGols, PaginaJogadoresJogo, PaginaJogos, PaginaScouts, SerieChance, TemporadaResumo)
from .protecao import protecao

VERSAO = "1.0.0"


@asynccontextmanager
async def ciclo(_):
    dados.validar_tudo()
    yield


app = FastAPI(
    title="Brasileirão em números",
    version=VERSAO,
    description="Tabelas, jogos, chances de título e rebaixamento rodada a rodada e avaliação do modelo. "
                "Só dados derivados. As rotas sem /v1 seguem funcionando, mas estão obsoletas.",
    lifespan=ciclo,
)
app.middleware("http")(protecao)


@app.exception_handler(HTTPException)
async def erro_http(_, e: HTTPException):
    return JSONResponse({"detalhe": e.detail}, e.status_code)


@app.exception_handler(RequestValidationError)
async def erro_parametro(_, e: RequestValidationError):
    return JSONResponse({"detalhe": "; ".join(f"{'.'.join(map(str, x['loc'][1:]))}: {x['msg']}" for x in e.errors())}, 422)


@app.exception_handler(ValidationError)
async def erro_dados(_, e: ValidationError):  # arquivo fora do contrato lido depois da subida
    return JSONResponse({"detalhe": "Os dados desta temporada estão fora do contrato."}, 500)


def _temporada(ano: int) -> dict:
    t = dados.temporada(ano)
    if t is None:
        raise HTTPException(404, f"Não há dados da temporada {ano}. Disponíveis: {dados.temporadas()}")
    return t


def _clube(nome: str) -> str | None:
    """Nome oficial do clube, sem diferenciar maiúsculas."""
    return next((c for c in _nomes() if c.lower() == nome.lower()), None)


def _nomes() -> list[str]:
    return sorted({l["clube"] for a in dados.temporadas() for l in dados.temporada(a)["tabelaFinal"]})


def _fatia(lista: list, limite: int, inicio: int) -> dict:
    return {"total": len(lista), "itens": lista[inicio:inicio + limite]}


def _pagina(lista: list, clube: str | None, campo_clube: str, atleta: str | None, campo_atleta: str, limite: int, inicio: int) -> dict:
    lista = [e for e in lista if (not clube or clube.lower() in e[campo_clube].lower()) and (not atleta or atleta.lower() in (e[campo_atleta] or "").lower())]
    return {"total": len(lista), "itens": lista[inicio:inicio + limite]}


api = APIRouter()


@api.get("/temporadas", response_model=list[TemporadaResumo])
def listar_temporadas():
    resumo = []
    for ano in dados.temporadas():
        t = dados.temporada(ano)
        resumo.append(TemporadaResumo(temporada=ano, rodadas=t["rodadas"], campeao=t["tabelaFinal"][0]["clube"], fonte=t["fonte"]))
    return resumo


@api.get("/temporadas/{ano}/tabela", response_model=list[LinhaTabela], responses={404: {"model": Erro}})
def tabela(ano: int, primeiros: int | None = Query(None, ge=1, le=40, description="Só os N primeiros")):
    linhas = _temporada(ano)["tabelaFinal"]
    if primeiros:
        linhas = linhas[:primeiros]
    return [LinhaTabela(**l, jogos=l["vitorias"] + l["empates"] + l["derrotas"]) for l in linhas]


def classificar(jogos: list[dict], ate: int) -> list[dict]:
    """Tabela com os jogos da rodada 1 até `ate`. Desempate: pontos, vitórias, saldo, gols pró (sem confronto direto)."""
    t: dict[str, dict] = {}
    for j in jogos:
        if j["rodada"] > ate:
            continue
        for clube, pro, contra in ((j["mandante"], j["golsMandante"], j["golsVisitante"]), (j["visitante"], j["golsVisitante"], j["golsMandante"])):
            l = t.setdefault(clube, dict(clube=clube, jogos=0, pontos=0, vitorias=0, empates=0, derrotas=0, golsPro=0, golsContra=0))
            l["jogos"] += 1
            l["golsPro"] += pro
            l["golsContra"] += contra
            ganho = (pro > contra) - (pro < contra)
            l["pontos"] += (3, 1, 0)[1 - ganho]
            l[("derrotas", "empates", "vitorias")[ganho + 1]] += 1
    for l in t.values():
        l["saldoGols"] = l["golsPro"] - l["golsContra"]
    ordem = sorted(t.values(), key=lambda l: (-l["pontos"], -l["vitorias"], -l["saldoGols"], -l["golsPro"], l["clube"]))
    return [dict(l, posicao=i) for i, l in enumerate(ordem, 1)]


@api.get("/temporadas/{ano}/rodadas/{rodada}", response_model=list[LinhaRodada], responses={404: {"model": Erro}})
def tabela_na_rodada(ano: int, rodada: int):
    t = _temporada(ano)
    if not 1 <= rodada <= t["rodadas"]:
        raise HTTPException(404, f"A temporada {ano} tem rodadas de 1 a {t['rodadas']}.")
    return classificar(t["jogos"], rodada)


@api.get("/temporadas/{ano}/jogos", response_model=PaginaJogos, responses={404: {"model": Erro}})
def jogos(ano: int,
          clube: str | None = Query(None, description="Mandante ou visitante, sem diferenciar maiúsculas"),
          rodada: int | None = Query(None, ge=1, le=46),
          limite: int = Query(100, ge=1, le=500),
          inicio: int = Query(0, ge=0)):
    lista = [j for j in _temporada(ano)["jogos"]
             if (rodada is None or j["rodada"] == rodada) and (not clube or clube.lower() in (j["mandante"].lower(), j["visitante"].lower()))]
    return PaginaJogos(total=len(lista), itens=lista[inicio:inicio + limite])


@api.get("/temporadas/{ano}/jogos/{id}", response_model=JogoCompleto, responses={404: {"model": Erro}})
def jogo(ano: int, id: int):
    t = _temporada(ano)
    j = next((j for j in t["jogos"] if j["id"] == id), None)
    if j is None:
        raise HTTPException(404, f"Não há o jogo {id} na temporada {ano}.")
    return dict(j, gols=[g for g in t["gols"] if g["jogo"] == id], cartoes=[c for c in t["cartoes"] if c["jogo"] == id],
                   escalacoes=[e for e in t["escalacoes"] if e["jogo"] == id],
                   arbitragem=[o for o in t["arbitragem"] if o["jogo"] == id])


def _eventos(ano: int, chave: str, clube: str | None, atleta: str | None, limite: int, inicio: int) -> dict:
    lista = [e for e in _temporada(ano)[chave]
             if (not clube or e["clube"].lower() == clube.lower()) and (not atleta or atleta.lower() in (e["atleta"] or "").lower())]
    return {"total": len(lista), "itens": lista[inicio:inicio + limite]}


@api.get("/temporadas/{ano}/gols", response_model=PaginaGols, responses={404: {"model": Erro}})
def gols(ano: int, clube: str | None = None, atleta: str | None = Query(None, description="Parte do nome"),
         limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    return _eventos(ano, "gols", clube, atleta, limite, inicio)


@api.get("/temporadas/{ano}/cartoes", response_model=PaginaCartoes, responses={404: {"model": Erro}})
def cartoes(ano: int, clube: str | None = None, atleta: str | None = Query(None, description="Parte do nome"),
            limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    return _eventos(ano, "cartoes", clube, atleta, limite, inicio)


@api.get("/temporadas/{ano}/escalacoes", response_model=PaginaEscalacoes, responses={404: {"model": Erro}})
def escalacoes(ano: int, jogo: int | None = None, clube: str | None = None, atleta: str | None = Query(None, description="Parte do nome"),
               limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    """Quem jogou e quem começou jogando. Só de 2024 em diante."""
    lista = [e for e in _temporada(ano)["escalacoes"] if jogo is None or e["jogo"] == jogo]
    return _pagina(lista, clube, "clube", atleta, "atleta", limite, inicio)


@api.get("/temporadas/{ano}/cartola", response_model=PaginaScoutsTemporada, responses={404: {"model": Erro}})
def cartola(ano: int, clube: str | None = None, atleta: str | None = Query(None, description="Parte do nome"),
            limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    """Scouts do Cartola FC somados na temporada (repositório caRtola). De 2014 a 2025, sem 2021."""
    return _pagina(_temporada(ano)["cartola"], clube, "clube", atleta, "atleta", limite, inicio)


@api.get("/temporadas/{ano}/artilheiros", response_model=list[Artilheiro], responses={404: {"model": Erro}})
def artilheiros(ano: int, primeiros: int = Query(10, ge=1, le=100)):
    """Gols contra não contam. A fonte só lista gols a partir de 2014."""
    total: dict[tuple, list] = {}
    for g in _temporada(ano)["gols"]:
        if g["tipo"] != "Gol Contra" and g["atleta"]:
            l = total.setdefault((g["atleta"], g["clube"]), [0, 0])
            l[0] += 1
            l[1] += g["tipo"] == "Penalty"
    ordem = sorted(total.items(), key=lambda kv: (-kv[1][0], kv[0]))[:primeiros]
    return [Artilheiro(atleta=a, clube=c, gols=n, penaltis=p) for (a, c), (n, p) in ordem]


@api.get("/temporadas/{ano}/chances", response_model=list[SerieChance] | list[ChanceNaRodada], responses={404: {"model": Erro}})
def chances(ano: int,
            clube: str | None = Query(None, description="Nome do clube, sem diferenciar maiúsculas"),
            tipo: Literal["titulo", "rebaixamento"] | None = None,
            rodada: int | None = Query(None, ge=0, le=46, description="Se informada, devolve só o valor naquela rodada")):
    t = _temporada(ano)
    if rodada is not None and rodada > t["rodadas"]:
        raise HTTPException(404, f"A temporada {ano} tem rodadas de 0 a {t['rodadas']}.")
    series = [s for s in t["chances"]["series"] if (not clube or s["clube"].lower() == clube.lower()) and (not tipo or s["tipo"] == tipo)]
    if rodada is None:
        return series
    return [ChanceNaRodada(clube=s["clube"], tipo=s["tipo"], rodada=rodada, chance=s["porRodada"][rodada]) for s in series]


@api.get("/temporadas/{ano}/avaliacao", response_model=list[Avaliacao], responses={404: {"model": Erro}})
def avaliacao(ano: int, versao: Literal["Modelo", "Mercado", "Combinado", "Ingênuo"] | None = None):
    return [l for l in _temporada(ano)["avaliacaoModelo"] if not versao or l["versao"] == versao]


@api.get("/arbitros", response_model=PaginaArbitros)
def arbitros(nome: str | None = Query(None, description="Parte do nome"), fifa: bool | None = None,
             limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    """Oficiais de arbitragem da Série A de 2018 em diante (súmulas da CBF), com os jogos mais apitados primeiro."""
    lista = [a for a in dados.arbitros() if (not nome or nome.lower() in a["nome"].lower()) and (fifa is None or a["fifa"] == fifa)]
    return _fatia(sorted(lista, key=lambda a: (-a["jogosComoArbitro"], a["nome"])), limite, inicio)


@api.get("/elencos", response_model=PaginaElencos)
def elencos(clube: str | None = None, atleta: str | None = Query(None, description="Parte do nome"), posicao: str | None = None,
            limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    """Jogadores da Série A com valor de mercado do Transfermarkt (dcaribou/transfermarkt-datasets), mais valiosos primeiro."""
    lista = [j for j in dados.elencos() if (not clube or j["clube"].lower() == clube.lower())
             and (not atleta or atleta.lower() in j["atleta"].lower()) and (not posicao or (j["posicao"] or "").lower() == posicao.lower())]
    return _fatia(sorted(lista, key=lambda j: -j["valorAtual"]), limite, inicio)


@api.get("/elencos/{id}", response_model=Jogador, responses={404: {"model": Erro}})
def jogador(id: int):
    j = next((j for j in dados.elencos() if j["id"] == id), None)
    if j is None:
        raise HTTPException(404, f"Não há o jogador {id} nos elencos.")
    return j


@api.get("/clubes", response_model=list[ClubeResumo])
def clubes():
    return [_resumo(c) for c in _nomes()]


def _resumo(clube: str) -> ClubeResumo:
    anos = [a for a in dados.temporadas() if any(l["clube"] == clube for l in dados.temporada(a)["tabelaFinal"])]
    return ClubeResumo(clube=clube, temporadas=len(anos), titulos=sum(dados.temporada(a)["tabelaFinal"][0]["clube"] == clube for a in anos))


@api.get("/clubes/{nome}", response_model=ClubeHistorico, responses={404: {"model": Erro}})
def clube(nome: str):
    oficial = _clube(nome)
    if oficial is None:
        raise HTTPException(404, f"Clube {nome} não encontrado.")
    historico = []
    for ano in dados.temporadas():
        t = dados.temporada(ano)
        linha = next((l for l in t["tabelaFinal"] if l["clube"] == oficial), None)
        if linha:
            meus = [j for j in t["jogos"] if oficial in (j["mandante"], j["visitante"])]
            elo = [j["eloMandante"] if j["mandante"] == oficial else j["eloVisitante"] for j in meus]
            historico.append(ClubeTemporada(temporada=ano, posicao=linha["posicao"], pontos=linha["pontos"],
                                            jogos=linha["vitorias"] + linha["empates"] + linha["derrotas"], eloFinal=next((e for e in reversed(elo) if e), None)))
    return ClubeHistorico(**_resumo(oficial).model_dump(), historico=historico)


def _privado(ano: int) -> dict:
    p = dados.privado(ano)
    if p is None:
        raise HTTPException(404, f"Sem dados privados da temporada {ano}. Eles só existem na máquina de quem coletou.")
    return p


privado = APIRouter(prefix="/privado/temporadas/{ano}", tags=["privado"])


@privado.get("/jogadores", response_model=PaginaJogadoresJogo, responses={404: {"model": Erro}})
def jogadores_fotmob(ano: int, clube: str | None = Query(None, description="Parte do nome, como o FotMob escreve"), atleta: str | None = None,
                     limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    """Estatística por jogador e jogo (FotMob). Só com BRASILEIRAO_DADOS_PRIVADOS."""
    return _pagina(_privado(ano)["jogadoresJogo"], clube, "time", atleta, "nome", limite, inicio)


@privado.get("/scouts", response_model=PaginaScouts, responses={404: {"model": Erro}})
def scouts_cartola(ano: int, clube: str | None = None, atleta: str | None = None,
                   limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    """Scouts da temporada por jogador (Cartola FC). Só com BRASILEIRAO_DADOS_PRIVADOS."""
    return _pagina(_privado(ano)["cartola"], clube, "clube", atleta, "atleta", limite, inicio)


@app.get("/saude")
def saude() -> dict:
    return {"estado": "ok", "versao": VERSAO, "temporadas": dados.temporadas()}


app.include_router(api, prefix="/v1")
app.include_router(privado, prefix="/v1")
app.include_router(api, deprecated=True)  # ponytail: rotas antigas até alguém precisar remover
