"""API de leitura com os resultados derivados do projeto Estatística do Brasileirão."""

import unicodedata
from contextlib import asynccontextmanager
from difflib import get_close_matches
from typing import Literal

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.exceptions import HTTPException as ErroHTTP

from . import dados
from . import modelos as m
from .modelos import (Arbitro, Artilheiro, Atleta, Avaliacao, Cartao, ChanceNaRodada, ClubeHistorico, ClubeResumo, ClubeTemporada, Confronto, Erro, Escalacao, Estadio,
                      Gol, JogadorJogo, Jogador, Jogo, JogoCompleto, LinhaRodada, LinhaTabela, Pagina, Publico, ScoutTemporada, SerieChance, TemporadaResumo,
                      TrocaTecnico)
from .protecao import protecao

VERSAO = "1.2.0"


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
app.add_middleware(GZipMiddleware, minimum_size=1000)


PADRAO = {404: "Rota não encontrada. Veja /docs.", 405: "Método não permitido: a API é só de leitura (GET)."}
MOTIVOS = {"int_parsing": "deve ser um número inteiro", "bool_parsing": "deve ser true ou false", "greater_than_equal": "deve ser no mínimo {ge}",
           "less_than_equal": "deve ser no máximo {le}", "literal_error": "valores aceitos: {expected}", "missing": "é obrigatório"}


@app.exception_handler(ErroHTTP)  # a do Starlette cobre também rota inexistente e método errado
async def erro_http(_, e: ErroHTTP):
    return JSONResponse({"detalhe": PADRAO.get(e.status_code, e.detail) if type(e) is ErroHTTP else e.detail}, e.status_code, e.headers)


def _motivo(x: dict) -> str:
    texto = MOTIVOS.get(x["type"], "valor inválido").format(**x.get("ctx", {})).replace(" or ", " ou ")
    return f"{'.'.join(map(str, x['loc'][1:]))}: {texto}"


@app.exception_handler(RequestValidationError)
async def erro_parametro(_, e: RequestValidationError):
    return JSONResponse({"detalhe": "; ".join(map(_motivo, e.errors()))}, 422)


@app.exception_handler(ValidationError)
async def erro_dados(_, e: ValidationError):  # arquivo fora do contrato lido depois da subida
    return JSONResponse({"detalhe": "Os dados desta temporada estão fora do contrato."}, 500)


def _temporada(ano: int) -> dict:
    t = dados.temporada(ano)
    if t is None:
        raise HTTPException(404, f"Não há dados da temporada {ano}. Disponíveis: {dados.temporadas()}")
    return t


def _chave(texto: str) -> str:
    """Compara nomes sem diferenciar acento nem maiúscula: "gremio" acha "Grêmio"."""
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)).casefold().strip()


def _nomes() -> list[str]:
    return sorted({l["clube"] for a in dados.temporadas() for l in dados.temporada(a)["tabelaFinal"]}, key=_chave)


def _clube(nome: str) -> str:
    """Nome oficial do clube; 404 com sugestões se não existir, em vez de uma lista vazia que parece resposta."""
    chave = _chave(nome)
    nomes = _nomes()
    oficial = next((c for c in nomes if _chave(c) == chave), None)
    if oficial is None:
        parecidos = [c for c in nomes if chave and chave in _chave(c)] or get_close_matches(nome, nomes, 3)
        raise HTTPException(404, f"Clube {nome} não encontrado." + (f" Você quis dizer: {', '.join(parecidos)}?" if parecidos else " Veja a lista em /v1/clubes."))
    return oficial


def _pagina(lista: list, clube: str | None, atleta: str | None, limite: int, inicio: int) -> dict:
    if clube:
        oficial = _clube(clube)
        lista = [e for e in lista if e["clube"] == oficial]
    if atleta:
        chave = _chave(atleta)
        lista = [e for e in lista if chave in _chave(e["atleta"] or "")]
    return _fatia(lista, limite, inicio)


def _fatia(lista: list, limite: int, inicio: int) -> dict:
    return {"total": len(lista), "itens": lista[inicio:inicio + limite]}


TOTAIS = ("gols", "penaltis", "amarelos", "vermelhos")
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
    vagas = {v["clube"]: v for v in (dados.complemento(ano) or {}).get("vagas", [])}
    return [{**l, **vagas.get(l["clube"], {}), "jogos": l["vitorias"] + l["empates"] + l["derrotas"]} for l in linhas]


def classificar(jogos: list[dict], ate: int, mando: str | None = None) -> list[dict]:
    """Tabela com os jogos da rodada 1 até `ate`. Desempate: pontos, vitórias, saldo, gols pró (sem confronto direto nem cartões)."""
    t: dict[str, dict] = {}
    for j in jogos:
        if j["rodada"] > ate:
            continue
        lados = ((j["mandante"], j["golsMandante"], j["golsVisitante"]), (j["visitante"], j["golsVisitante"], j["golsMandante"]))
        for clube, pro, contra in lados[:1] if mando == "casa" else lados[1:] if mando == "fora" else lados:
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
def tabela_na_rodada(ano: int, rodada: int, mando: Literal["casa", "fora"] | None = Query(None, description="Só jogos em casa ou só fora")):
    """Só o que aconteceu em campo: pontos dados ou tirados pelo STJD aparecem apenas na tabela final."""
    t = _temporada(ano)
    if not 1 <= rodada <= t["rodadas"]:
        raise HTTPException(404, f"A temporada {ano} tem rodadas de 1 a {t['rodadas']}.")
    return classificar(t["jogos"], rodada, mando)


@api.get("/temporadas/{ano}/jogos", response_model=Pagina[Jogo], responses={404: {"model": Erro}})
def jogos(ano: int,
          clube: str | None = Query(None, description="Mandante ou visitante, sem diferenciar acentos nem maiúsculas"),
          rodada: int | None = Query(None, ge=1, le=46),
          limite: int = Query(100, ge=1, le=500),
          inicio: int = Query(0, ge=0)):
    oficial = _clube(clube) if clube else None
    lista = [j for j in _temporada(ano)["jogos"]
             if (rodada is None or j["rodada"] == rodada) and (oficial is None or oficial in (j["mandante"], j["visitante"]))]
    return _fatia(lista, limite, inicio)


@api.get("/temporadas/{ano}/jogos/{id}", response_model=JogoCompleto, responses={404: {"model": Erro}})
def jogo(ano: int, id: int):
    t = _temporada(ano)
    j = next((j for j in t["jogos"] if j["id"] == id), None)
    if j is None:
        raise HTTPException(404, f"Não há o jogo {id} na temporada {ano}.")
    return dict(j, gols=[g for g in t["gols"] if g["jogo"] == id], cartoes=[c for c in t["cartoes"] if c["jogo"] == id],
                   escalacoes=[e for e in t["escalacoes"] if e["jogo"] == id],
                   arbitragem=[o for o in t["arbitragem"] if o["jogo"] == id])


@api.get("/temporadas/{ano}/gols", response_model=Pagina[Gol], responses={404: {"model": Erro}})
def gols(ano: int, clube: str | None = None, atleta: str | None = Query(None, description="Parte do nome"),
         limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    return _pagina(_temporada(ano)["gols"], clube, atleta, limite, inicio)


@api.get("/temporadas/{ano}/cartoes", response_model=Pagina[Cartao], responses={404: {"model": Erro}})
def cartoes(ano: int, clube: str | None = None, atleta: str | None = Query(None, description="Parte do nome"),
            limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    return _pagina(_temporada(ano)["cartoes"], clube, atleta, limite, inicio)


@api.get("/temporadas/{ano}/escalacoes", response_model=Pagina[Escalacao], responses={404: {"model": Erro}})
def escalacoes(ano: int, jogo: int | None = None, clube: str | None = None, atleta: str | None = Query(None, description="Parte do nome"),
               limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    """Quem jogou e quem começou jogando. Só de 2024 em diante."""
    lista = [e for e in _temporada(ano)["escalacoes"] if jogo is None or e["jogo"] == jogo]
    return _pagina(lista, clube, atleta, limite, inicio)


@api.get("/temporadas/{ano}/cartola", response_model=Pagina[ScoutTemporada], responses={404: {"model": Erro}})
def cartola(ano: int, clube: str | None = None, atleta: str | None = Query(None, description="Parte do nome"),
            limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    """Scouts do Cartola FC somados na temporada (caRtola e, em 2026, API do Cartola FC). De 2014 em diante, sem 2021."""
    return _pagina(_temporada(ano)["cartola"], clube, atleta, limite, inicio)


@api.get("/temporadas/{ano}/artilheiros", response_model=list[Artilheiro], responses={404: {"model": Erro}})
def artilheiros(ano: int, primeiros: int = Query(10, ge=1, le=100)):
    """Gols contra não contam. Antes de 2014 não há lista de gols: vêm só os primeiros colocados, da Wikipédia."""
    if not _temporada(ano)["gols"]:
        return (dados.complemento(ano) or {}).get("artilheiros", [])[:primeiros]
    total: dict[tuple, list] = {}
    for g in _temporada(ano)["gols"]:
        if g["tipo"] != "Gol Contra" and g["atleta"]:
            l = total.setdefault((g["atleta"], g["clube"]), [0, 0])
            l[0] += 1
            l[1] += g["tipo"] == "Penalty"
    ordem = sorted(total.items(), key=lambda kv: (-kv[1][0], kv[0]))[:primeiros]
    return [Artilheiro(atleta=a, clube=c, gols=n, penaltis=p) for (a, c), (n, p) in ordem]


@api.get("/temporadas/{ano}/publico", response_model=Publico, responses={404: {"model": Erro}})
def publico(ano: int):
    """De 2018 em diante, pagantes dos boletins da CBF. Antes, total da Wikipédia, com média por clube em 2005 e de 2010 a 2014."""
    por_clube: dict[str, list[int]] = {}
    for j in _temporada(ano)["jogos"]:
        if j["publico"]:
            por_clube.setdefault(j["mandante"], []).append(j["publico"])
    if por_clube:
        todos = [p for ps in por_clube.values() for p in ps]
        total, jogos, fonte = sum(todos), len(todos), "boletins financeiros da CBF"
        medias = [{"clube": c, "media": round(sum(ps) / len(ps))} for c, ps in por_clube.items()]
    else:
        w = dados.complemento(ano) or {}
        total, jogos, medias, fonte = w.get("publicoTotal"), w.get("publicoJogos"), w.get("publicoPorClube", []), "Wikipédia (CC BY-SA 4.0)"
    return {"temporada": ano, "total": total, "jogos": jogos, "media": round(total / jogos) if total and jogos else None, "fonte": fonte,
            "clubes": sorted(medias, key=lambda c: -c["media"])}


@api.get("/temporadas/{ano}/tecnicos", response_model=list[TrocaTecnico], responses={404: {"model": Erro}})
def trocas_de_tecnico(ano: int, clube: str | None = None):
    """Trocas de técnico durante a temporada, da Wikipédia. Sem 2005, 2006 e 2007."""
    _temporada(ano)
    oficial = _clube(clube) if clube else None
    return [t for t in (dados.complemento(ano) or {}).get("trocas", []) if oficial is None or t["clube"] == oficial]


@api.get("/temporadas/{ano}/chances", response_model=list[SerieChance] | list[ChanceNaRodada], responses={404: {"model": Erro}})
def chances(ano: int,
            clube: str | None = Query(None, description="Nome do clube, sem diferenciar acentos nem maiúsculas"),
            tipo: Literal["titulo", "g4", "g6", "rebaixamento"] | None = None,
            rodada: int | None = Query(None, ge=0, le=46, description="Se informada, devolve só o valor naquela rodada")):
    t = _temporada(ano)
    if rodada is not None and rodada > t["rodadas"]:
        raise HTTPException(404, f"A temporada {ano} tem rodadas de 0 a {t['rodadas']}.")
    oficial = _clube(clube) if clube else None
    series = [s for s in t["chances"]["series"] if (oficial is None or s["clube"] == oficial) and (not tipo or s["tipo"] == tipo)]
    if rodada is None:
        return series
    return [ChanceNaRodada(clube=s["clube"], tipo=s["tipo"], rodada=rodada, chance=s["porRodada"][rodada]) for s in series]


@api.get("/temporadas/{ano}/avaliacao", response_model=list[Avaliacao], responses={404: {"model": Erro}})
def avaliacao(ano: int, versao: Literal["Modelo", "Mercado", "Combinado", "Ingênuo"] | None = None):
    return [l for l in _temporada(ano)["avaliacaoModelo"] if not versao or l["versao"] == versao]


@api.get("/arbitros", response_model=Pagina[Arbitro])
def arbitros(nome: str | None = Query(None, description="Parte do nome"), fifa: bool | None = None,
             limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    """Oficiais de arbitragem da Série A de 2018 em diante (súmulas da CBF), com os jogos mais apitados primeiro."""
    lista = [a for a in dados.arbitros() if (not nome or _chave(nome) in _chave(a["nome"])) and (fifa is None or a["fifa"] == fifa)]
    return _fatia(sorted(lista, key=lambda a: (-a["jogosComoArbitro"], a["nome"])), limite, inicio)


@api.get("/elencos", response_model=Pagina[Jogador])
def elencos(clube: str | None = None, atleta: str | None = Query(None, description="Parte do nome"), posicao: str | None = None,
            limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    """Jogadores da Série A com valor de mercado do Transfermarkt (dcaribou/transfermarkt-datasets), mais valiosos primeiro."""
    lista = [j for j in dados.elencos() if not posicao or _chave(j["posicao"] or "") == _chave(posicao)]
    return _pagina(sorted(lista, key=lambda j: -j["valorAtual"]), clube, atleta, limite, inicio)


@api.get("/elencos/{id}", response_model=Jogador, responses={404: {"model": Erro}})
def jogador(id: int):
    j = next((j for j in dados.elencos() if j["id"] == id), None)
    if j is None:
        raise HTTPException(404, f"Não há o jogador {id} nos elencos.")
    return j


@api.get("/atletas", response_model=Pagina[Atleta], responses={404: {"model": Erro}})
def atletas(nome: str | None = Query(None, description="Parte do nome"), clube: str | None = Query(None, description="Só o que fez por este clube"),
            limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    """Gols e cartões de cada jogador somados de 2014 em diante, maiores artilheiros primeiro. Gols contra não contam.
    A fonte só traz o nome: quem tem o mesmo nome aparece junto, e `temporadas` ajuda a separar."""
    chave, oficial = _chave(nome or ""), _clube(clube) if clube else None
    conta: dict[str, dict[tuple, dict]] = {}
    for ano in dados.temporadas():
        t = dados.temporada(ano)
        for e, campos in [(g, ("gols", "penaltis") if g["tipo"] == "Penalty" else ("gols",)) for g in t["gols"] if g["tipo"] != "Gol Contra"] + \
                         [(c, ("vermelhos" if c["cartao"] == "Vermelho" else "amarelos",)) for c in t["cartoes"]]:
            if e["atleta"] and (oficial is None or e["clube"] == oficial):
                linha = conta.setdefault(e["atleta"], {}).setdefault((ano, e["clube"]), dict.fromkeys(TOTAIS, 0))
                for campo in campos:
                    linha[campo] += 1
    lista = [{"atleta": a, **{k: sum(l[k] for l in linhas.values()) for k in TOTAIS},
              "temporadas": [{"temporada": ano, "clube": c, **l} for (ano, c), l in linhas.items()]} for a, linhas in conta.items() if chave in _chave(a)]
    return _fatia(sorted(lista, key=lambda a: (-a["gols"], _chave(a["atleta"]))), limite, inicio)


@api.get("/estadios", response_model=Pagina[Estadio])
def estadios(nome: str | None = Query(None, description="Parte de qualquer nome ou apelido"), uf: str | None = None,
             limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    """Estádios que receberam jogos da Série A desde 2003, com coordenadas (Wikidata)."""
    lista = [e for e in dados.estadios() if (not uf or _chave(uf) == _chave(e["uf"] or ""))
             and (not nome or any(_chave(nome) in _chave(n) for n in [e["nome"], *e["nomes"]]))]
    return _fatia(lista, limite, inicio)


@api.get("/confrontos", response_model=Confronto, responses={404: {"model": Erro}})
def confrontos(clube: str, adversario: str, mando: Literal["casa", "fora"] | None = Query(None, description="Mando do primeiro clube")):
    """Retrospecto entre dois clubes na Série A desde 2003, com todas as partidas."""
    a, b = _clube(clube), _clube(adversario)
    if a == b:
        raise HTTPException(422, "Escolha dois clubes diferentes.")
    partidas = [dict(j, temporada=ano) for ano in dados.temporadas() for j in dados.temporada(ano)["jogos"]
                if (mando != "fora" and (j["mandante"], j["visitante"]) == (a, b)) or (mando != "casa" and (j["mandante"], j["visitante"]) == (b, a))]
    resumo = next((l for l in classificar(partidas, 99) if l["clube"] == a), dict.fromkeys(("jogos", "vitorias", "empates", "derrotas", "golsPro", "golsContra"), 0))
    return {**resumo, "clube": a, "adversario": b, "partidas": partidas}


@api.get("/clubes", response_model=list[ClubeResumo])
def clubes():
    return [_resumo(c) for c in _nomes()]


def _resumo(clube: str) -> ClubeResumo:
    anos = [a for a in dados.temporadas() if any(l["clube"] == clube for l in dados.temporada(a)["tabelaFinal"])]
    return ClubeResumo(**dados.clubes().get(clube, {"clube": clube}), temporadas=len(anos), titulos=sum(dados.temporada(a)["tabelaFinal"][0]["clube"] == clube for a in anos))


@api.get("/clubes/{nome}", response_model=ClubeHistorico, responses={404: {"model": Erro}})
def clube(nome: str):
    oficial = _clube(nome)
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


@privado.get("/jogadores", response_model=Pagina[JogadorJogo], responses={404: {"model": Erro}})
def jogadores_fotmob(ano: int, clube: str | None = Query(None, description="Parte do nome, como o FotMob escreve"), atleta: str | None = None,
                     limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    """Estatística por jogador e jogo (FotMob). Só com BRASILEIRAO_DADOS_PRIVADOS."""
    lista = [j for j in _privado(ano)["jogadoresJogo"] if _chave(clube or "") in _chave(j["time"]) and _chave(atleta or "") in _chave(j["nome"])]
    return _fatia(lista, limite, inicio)


@privado.get("/scouts", response_model=Pagina[ScoutTemporada], responses={404: {"model": Erro}})
def scouts_cartola(ano: int, clube: str | None = None, atleta: str | None = None,
                   limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
    """Scouts da temporada por jogador (Cartola FC). Só com BRASILEIRAO_DADOS_PRIVADOS."""
    return _pagina(_privado(ano)["cartola"], clube, atleta, limite, inicio)


def _rota_privada(rota: str, chave: str, modelo, descricao: str) -> None:
    @privado.get(rota, response_model=Pagina[modelo], responses={404: {"model": Erro}}, name=chave, description=descricao)
    def listar(ano: int, jogo: int | None = Query(None, description="Identificação do jogo no FotMob"), clube: str | None = None,
               atleta: str | None = Query(None, description="Parte do nome"), limite: int = Query(100, ge=1, le=500), inicio: int = Query(0, ge=0)):
        oficial = _clube(clube) if clube else None
        lista = [e for e in _privado(ano)[chave]
                 if (jogo is None or e.get("jogo") == jogo) and (oficial is None or oficial in (e.get("clube"), e.get("mandante"), e.get("visitante")))
                 and (not atleta or _chave(atleta) in _chave(e.get("nome") or e.get("apelido") or ""))]
        return _fatia(lista, limite, inicio)


for r in (("/jogos", "jogosFotmob", m.JogoFotmob, "Jogos do FotMob com xG e estatística por time; `jogoApi` é o id nos endpoints públicos."),
          ("/chutes", "chutes", m.Chute, "Mapa de chutes com xG."),
          ("/posicoes", "posicoesTitulares", m.PosicaoTitular, "Onde cada titular jogou."),
          ("/eventos", "eventos", m.EventoFotmob, "Gols, cartões, substituições e VAR."),
          ("/situacao", "statusCartola", m.StatusCartola, "Provável, dúvida, suspenso ou contundido antes de cada rodada (Cartola FC)."),
          ("/lesionados", "lesionados", m.Lesionado, "Lesionados em cada dia de coleta (Transfermarkt).")):
    _rota_privada(*r)


@app.get("/saude")
def saude() -> dict:
    return {"estado": "ok", "versao": VERSAO, "temporadas": dados.temporadas()}


app.include_router(api, prefix="/v1")
app.include_router(privado, prefix="/v1")
app.include_router(api, deprecated=True)  # shortcut: rotas antigas até alguém precisar remover
