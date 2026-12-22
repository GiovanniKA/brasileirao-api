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


class EstatClube(BaseModel):
    chutes: int | None = None
    chutesNoAlvo: int | None = None
    posse: int | None = Field(None, description="%")
    passes: int | None = None
    faltas: int | None = None
    impedimentos: int | None = None
    escanteios: int | None = None


class Jogo(BaseModel):
    id: int
    rodada: int
    data: str = Field(description="AAAA-MM-DD")
    hora: str | None = None
    mandante: str
    visitante: str
    golsMandante: int
    golsVisitante: int
    arena: str | None = None
    arbitro: str | None = None
    placarIntervaloMandante: int | None = None
    placarIntervaloVisitante: int | None = None
    tecnicoMandante: str | None = None
    tecnicoVisitante: str | None = None
    formacaoMandante: str | None = None
    formacaoVisitante: str | None = None
    estatMandante: EstatClube | None = Field(None, description="Disponível a partir de 2015, quando a fonte informa")
    estatVisitante: EstatClube | None = None
    publico: int | None = Field(None, description="Pagantes; boletim financeiro da CBF, a partir de 2018")
    renda: float | None = Field(None, description="Renda bruta em R$")
    eloMandante: float | None = Field(None, description="Rating do modelo antes do jogo; nulo se a base não cobre o jogo")
    eloVisitante: float | None = None


class Gol(BaseModel):
    jogo: int
    clube: str = Field(description="Clube a quem o gol foi creditado (no gol contra, o beneficiado)")
    atleta: str | None = None
    minuto: str | None = Field(None, description='"45+2" = 2 minutos de acréscimo')
    tipo: str | None = Field(None, description='"Penalty", "Gol Contra" ou vazio')


class Cartao(BaseModel):
    jogo: int
    clube: str
    atleta: str | None = None
    minuto: str | None = Field(None, description="Vazio se aplicado depois do jogo")
    cartao: Literal["Amarelo", "Vermelho"]


class Escalacao(BaseModel):
    jogo: int
    clube: str
    atleta: str
    numero: str | None = None
    posicao: str | None = Field(None, description="G, D, M ou F")
    titular: bool


class ScoutTemporada(BaseModel):
    atleta: str | None = None
    clube: str
    desarmes: float | None = None
    faltasSofridas: float | None = None
    faltasCometidas: float | None = None
    defesasDificeis: float | None = None
    finalizacoesFora: float | None = None
    trave: float | None = None
    defesas: float | None = None
    passesErrados: float | None = None
    impedimentos: float | None = None


class Oficial(BaseModel):
    jogo: int
    funcao: str = Field(description="arbitro, assistente, assistente_adicional, quarto_arbitro, quinto_arbitro, var, avar, suporte_var ou avaliacao")
    nome: str


class Arbitro(BaseModel):
    id: int
    nome: str
    uf: str | None = None
    fifa: bool
    jogos: int = Field(description="Em qualquer função")
    jogosComoArbitro: int
    primeiraTemporada: int
    ultimaTemporada: int
    amarelos: int
    vermelhos: int
    vitoriasMandante: int
    empates: int
    vitoriasVisitante: int


class PaginaArbitros(BaseModel):
    total: int
    itens: list[Arbitro]


class Jogador(BaseModel):
    id: int = Field(description="Código do Transfermarkt")
    atleta: str
    clube: str
    posicao: str | None = None
    subPosicao: str | None = None
    nacionalidade: str | None = None
    pe: str | None = None
    alturaCm: int | None = None
    valorAtual: int = Field(description="Euros")
    valorMaximo: int | None = None
    valores: list[tuple[str, int]] = Field(description="Histórico: [data, euros]")


class PaginaElencos(BaseModel):
    total: int
    itens: list[Jogador]


class PaginaEscalacoes(BaseModel):
    total: int
    itens: list[Escalacao]


class PaginaScoutsTemporada(BaseModel):
    total: int
    itens: list[ScoutTemporada]


class PaginaJogos(BaseModel):
    total: int
    itens: list[Jogo]


class PaginaGols(BaseModel):
    total: int
    itens: list[Gol]


class PaginaCartoes(BaseModel):
    total: int
    itens: list[Cartao]


class JogoCompleto(Jogo):
    gols: list[Gol]
    cartoes: list[Cartao]
    escalacoes: list[Escalacao]
    arbitragem: list[Oficial]


class Artilheiro(BaseModel):
    atleta: str
    clube: str
    gols: int
    penaltis: int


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
    gols: list[Gol]
    cartoes: list[Cartao]
    escalacoes: list[Escalacao] = []
    cartola: list[ScoutTemporada] = []
    arbitragem: list[Oficial] = []

    @model_validator(mode="after")
    def _contrato(self):
        for s in self.chances.series:
            assert len(s.porRodada) == self.rodadas + 1, f"{s.clube}: porRodada deve ter {self.rodadas + 1} valores"
        assert [l.posicao for l in self.tabelaFinal] == list(range(1, len(self.tabelaFinal) + 1)), "posições fora de ordem"
        ids = {j.id for j in self.jogos}
        assert len(ids) == len(self.jogos), "ids de jogos repetidos"
        assert all(e.jogo in ids for e in self.gols + self.cartoes + self.escalacoes + self.arbitragem), "gol, cartão ou escalação de um jogo que não existe"
        return self


# Pasta privada (veja scripts/exportar_privado.py): nunca versionada.
class JogadorJogo(BaseModel):
    jogo: int = Field(description="Identificação do jogo no FotMob, não a dos outros endpoints")
    rodada: int
    data: str
    nome: str
    time: str
    fotmob_rating: float | None = None
    minutes_played: float | None = None
    goals: float | None = None
    assists: float | None = None
    expected_goals__xg: float | None = None
    expected_assists__xa: float | None = None
    total_shots: float | None = None
    shots_on_target: float | None = None
    accurate_passes: float | None = None
    chances_created: float | None = None
    touches: float | None = None
    successful_dribbles: float | None = None
    tackles: float | None = None
    interceptions: float | None = None
    clearances: float | None = None
    duels_won: float | None = None
    duels_lost: float | None = None
    saves: float | None = None


class ScoutCartola(BaseModel):
    atleta: str | None = None
    clube: str
    desarmes: float | None = None
    faltasSofridas: float | None = None
    faltasCometidas: float | None = None
    defesasDificeis: float | None = None
    finalizacoesFora: float | None = None
    trave: float | None = None
    defesas: float | None = None
    passesErrados: float | None = None
    impedimentos: float | None = None


class ArquivoPrivado(BaseModel):
    temporada: int
    jogadoresJogo: list[JogadorJogo]
    cartola: list[ScoutCartola]


class PaginaJogadoresJogo(BaseModel):
    total: int
    itens: list[JogadorJogo]


class PaginaScouts(BaseModel):
    total: int
    itens: list[ScoutCartola]
