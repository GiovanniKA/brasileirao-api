"""Formato das respostas da API."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator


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


class LinhaRodada(BaseModel):
    posicao: int
    clube: str
    jogos: int
    pontos: int
    vitorias: int
    empates: int
    derrotas: int
    golsPro: int
    golsContra: int
    saldoGols: int


class Jogo(BaseModel):
    rodada: int
    data: str = Field(description="AAAA-MM-DD")
    mandante: str
    visitante: str
    golsMandante: int
    golsVisitante: int
    eloMandante: float | None = Field(None, description="Rating do modelo antes do jogo; nulo se a base não cobre o jogo")
    eloVisitante: float | None = None


class PaginaJogos(BaseModel):
    total: int
    itens: list[Jogo]


class ClubeResumo(BaseModel):
    clube: str
    temporadas: int
    titulos: int


class ClubeTemporada(BaseModel):
    temporada: int
    posicao: int
    pontos: int
    jogos: int
    eloFinal: float | None = Field(None, description="Rating antes do último jogo da Série A na temporada")


class ClubeHistorico(ClubeResumo):
    historico: list[ClubeTemporada]


# Arquivo de dados (docs/contrato-dados.md): a leitura recusa o que não cumprir o contrato.
class _Linha(BaseModel):
    posicao: int
    clube: str
    pontos: int
    vitorias: int
    empates: int
    derrotas: int
    saldoGols: int

    @model_validator(mode="after")
    def _pontos(self):
        assert self.pontos == 3 * self.vitorias + self.empates, f"{self.clube}: pontos != 3*vitorias + empates"
        return self


class _Avaliacao(Avaliacao):
    versao: Literal["Modelo", "Mercado", "Combinado", "Ingênuo"]


class _Chances(BaseModel):
    descricao: str
    series: list[SerieChance]


class ArquivoTemporada(BaseModel):
    temporada: int
    fonte: str
    rodadas: int
    tabelaFinal: list[_Linha] = Field(min_length=1)
    chances: _Chances
    avaliacaoModelo: list[_Avaliacao]
    jogos: list[Jogo]

    @model_validator(mode="after")
    def _contrato(self):
        for s in self.chances.series:
            assert len(s.porRodada) == self.rodadas + 1, f"{s.clube}: porRodada deve ter {self.rodadas + 1} valores"
        assert [l.posicao for l in self.tabelaFinal] == list(range(1, len(self.tabelaFinal) + 1)), "posições fora de ordem"
        return self
