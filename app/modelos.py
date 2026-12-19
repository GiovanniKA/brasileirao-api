"""Formato das respostas da API."""

from typing import Literal

from pydantic import BaseModel, Field


class LinhaTabela(BaseModel):
    posicao: int
    clube: str
    pontos: int
    vitorias: int
    empates: int
    derrotas: int
    saldoGols: int
    jogos: int = Field(description="vitórias + empates + derrotas")


class SerieChance(BaseModel):
    clube: str
    tipo: Literal["titulo", "rebaixamento"]
    porRodada: list[float] = Field(description="Chance em %, uma por rodada; o índice 0 é antes da 1ª rodada.")


class ChanceNaRodada(BaseModel):
    clube: str
    tipo: Literal["titulo", "rebaixamento"]
    rodada: int
    chance: float


class Avaliacao(BaseModel):
    versao: str
    recorte: str
    jogos: int
    perdaLog: float = Field(description="Menor é melhor. Chutar 1/3 em tudo dá 1,099.")
    brier: float
    acertoFavorito: float


class TemporadaResumo(BaseModel):
    temporada: int
    rodadas: int
    campeao: str
    fonte: str


class Erro(BaseModel):
    detalhe: str
