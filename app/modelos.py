"""Formato das respostas da API."""

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, Field, model_validator


T = TypeVar("T")


class Pagina(BaseModel, Generic[T]):
    total: int = Field(description="Quantos itens o filtro achou, antes de paginar")
    itens: list[T]


class LinhaTabela(BaseModel):
    posicao: int
    clube: str
    pontos: int
    vitorias: int
    empates: int
    derrotas: int
    saldoGols: int
    ajustePontos: int = Field(0, description="Pontos dados ou tirados pelo STJD, já somados em `pontos`")
    jogos: int = Field(description="vitórias + empates + derrotas")
    libertadores: bool | None = Field(None, description="Classificado à Libertadores seguinte, por esta posição ou por uma copa")
    sulAmericana: bool | None = Field(None, description="Nulo quando a fonte não informa")
    rebaixado: bool | None = None


class SerieChance(BaseModel):
    clube: str
    tipo: Literal["titulo", "g4", "g6", "rebaixamento"]
    porRodada: list[float] = Field(description="Chance em %, uma por rodada; o índice 0 é antes da 1ª rodada.")


class ChanceNaRodada(BaseModel):
    clube: str
    tipo: Literal["titulo", "g4", "g6", "rebaixamento"]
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


class Clima(BaseModel):
    temperatura: float | None = Field(None, description="°C na hora do início")
    chuva: float | None = Field(None, description="mm na hora do início")
    umidade: float | None = Field(None, description="%")
    vento: float | None = Field(None, description="km/h")


class Jogo(BaseModel):
    id: int
    rodada: int
    data: str = Field(description="AAAA-MM-DD")
    hora: str | None = None
    mandante: str
    visitante: str
    golsMandante: int
    golsVisitante: int
    arena: str | None = Field(None, description="Nome como a fonte do jogo escreve")
    estadio: str | None = Field(None, description="`id` em /estadios, que junta apelidos do mesmo estádio")
    clima: Clima | None = Field(None, description="Reanálise Open-Meteo para o local e a hora do início")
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


class JogoCompleto(Jogo):
    gols: list[Gol]
    cartoes: list[Cartao]
    escalacoes: list[Escalacao]
    arbitragem: list[Oficial]


class Artilheiro(BaseModel):
    atleta: str
    clube: str
    gols: int
    penaltis: int | None = Field(None, description="Nulo antes de 2014, quando a fonte não separa")


class AtletaTemporada(BaseModel):
    temporada: int
    clube: str
    gols: int
    penaltis: int = Field(description="Já contados em `gols`")
    amarelos: int
    vermelhos: int


class Atleta(BaseModel):
    atleta: str
    gols: int
    penaltis: int
    amarelos: int
    vermelhos: int
    temporadas: list[AtletaTemporada] = Field(description="Uma linha por temporada e clube em que fez gol ou levou cartão")


class ClubeInfo(BaseModel):
    clube: str
    nomeCompleto: str | None = None
    cidade: str | None = None
    uf: str | None = None
    fundacao: str | None = Field(None, description="AAAA-MM-DD ou AAAA")
    wikidata: str | None = None


class ClubeResumo(ClubeInfo):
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


class Estadio(BaseModel):
    id: str = Field(description="Código do Wikidata")
    nome: str
    nomes: list[str] = Field(description="Grafias usadas em `arena`")
    cidade: str | None = None
    uf: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    capacidade: int | None = None
    inauguracao: str | None = None


class Confronto(BaseModel):
    clube: str
    adversario: str
    jogos: int
    vitorias: int
    empates: int
    derrotas: int
    golsPro: int
    golsContra: int
    partidas: list["JogoNaTemporada"]


class JogoNaTemporada(Jogo):
    temporada: int


class PublicoClube(BaseModel):
    clube: str
    media: int = Field(description="Como mandante")


class Publico(BaseModel):
    temporada: int
    total: int | None
    jogos: int | None = Field(description="Jogos com público informado e maior que zero")
    media: int | None
    fonte: str
    clubes: list[PublicoClube]


class TrocaTecnico(BaseModel):
    clube: str
    saiu: str | None = None
    entrou: str | None = None
    data: str | None = Field(None, description="Da saída")
    motivo: str | None = Field(None, description="demitido, pediu para sair, fim da interinidade ou contratado por outro clube")


class ArtilheiroWikipedia(BaseModel):
    atleta: str
    clube: str
    gols: int


class Vaga(BaseModel):
    clube: str
    libertadores: bool | None = None
    sulAmericana: bool | None = None
    rebaixado: bool | None = None


class ComplementoTemporada(BaseModel):
    """dados/wikipedia.json, sob CC BY-SA 4.0."""
    temporada: int
    fontes: list[str]
    artilheiros: list[ArtilheiroWikipedia]
    publicoTotal: int | None = None
    publicoJogos: int | None = None
    publicoPorClube: list[PublicoClube]
    trocas: list[TrocaTecnico]
    vagas: list[Vaga]


# Arquivo de dados (docs/contrato-dados.md): a leitura recusa o que não cumprir o contrato.
class _Linha(BaseModel):
    posicao: int
    clube: str
    pontos: int
    vitorias: int
    empates: int
    derrotas: int
    saldoGols: int
    ajustePontos: int = 0

    @model_validator(mode="after")
    def _pontos(self):
        assert self.pontos == 3 * self.vitorias + self.empates + self.ajustePontos, f"{self.clube}: pontos != 3*vitorias + empates + ajustePontos"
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


class EstatFotmob(BaseModel):
    posse: float | None = Field(None, description="%")
    xg: float | None = None
    xgBolaRolando: float | None = None
    xgBolaParada: float | None = None
    xgSemPenalti: float | None = None
    xgNoAlvo: float | None = None
    chutes: float | None = None
    chutesNoAlvo: float | None = None
    chutesParaFora: float | None = None
    chutesBloqueados: float | None = None
    chutesNaArea: float | None = None
    chutesForaArea: float | None = None
    trave: float | None = None
    grandesChances: float | None = None
    grandesChancesPerdidas: float | None = None
    toquesAreaRival: float | None = None
    passes: float | None = None
    passesCertos: float | None = None
    bolasLongasCertas: float | None = None
    cruzamentosCertos: float | None = None
    escanteios: float | None = None
    faltas: float | None = None
    impedimentos: float | None = None
    desarmes: float | None = None
    interceptacoes: float | None = None
    cortes: float | None = None
    defesas: float | None = None
    duelosGanhos: float | None = None
    duelosAereosGanhos: float | None = None
    dribles: float | None = None
    cartoesAmarelos: float | None = None
    cartoesVermelhos: float | None = None


class JogoFotmob(BaseModel):
    jogo: int = Field(description="Identificação do jogo no FotMob")
    jogoApi: int | None = Field(None, description="`id` do jogo nos outros endpoints; nulo se não casou")
    rodada: int
    data: str = Field(description="AAAA-MM-DD, em UTC")
    mandante: str
    visitante: str
    golsMandante: int | None = None
    golsVisitante: int | None = None
    arbitro: str | None = None
    estadio: str | None = None
    cidade: str | None = None
    publico: int | None = None
    tecnicoMandante: str | None = None
    tecnicoVisitante: str | None = None
    formacaoMandante: str | None = None
    formacaoVisitante: str | None = None
    estatMandante: EstatFotmob | None = None
    estatVisitante: EstatFotmob | None = None


class Chute(BaseModel):
    jogo: int
    clube: str | None = None
    jogadorFm: int | None = None
    nome: str | None = None
    minuto: int | None = None
    x: float = Field(description="Metros num campo de 105 x 68, atacando para x = 105")
    y: float
    xg: float | None = None
    xgNoAlvo: float | None = None
    resultado: str | None = Field(None, description="Goal, AttemptSaved, Miss ou Post")
    situacao: str | None = None
    parte: str | None = None
    gol: bool | None = None
    contra: bool | None = Field(None, description="Gol contra: `clube` é o de quem chutou; o gol vale para o adversário")


class PosicaoTitular(BaseModel):
    jogo: int
    clube: str
    jogadorFm: int | None = None
    nome: str | None = None
    formacao: str | None = None
    posicaoId: int | None = None
    x: float | None = Field(None, description="Profundidade: 0 no próprio gol, 1 no do rival")
    y: float | None = Field(None, description="Largura, de 0 a 1")


class EventoFotmob(BaseModel):
    jogo: int
    clube: str | None = None
    minuto: int | None = None
    acrescimo: int | None = None
    tipo: str = Field(description="Goal, Card, Substitution ou VAR")
    jogadorFm: int | None = Field(None, description="Na substituição, quem entrou")
    nome: str | None = None
    saiuFm: int | None = None
    cartao: str | None = None
    motivo: str | None = None
    var: str | None = None
    golContra: bool | None = None
    lesao: bool | None = None


class StatusCartola(BaseModel):
    rodada: int = Field(description="A situação vale antes desta rodada")
    atletaId: int
    apelido: str | None = None
    clube: str | None = None
    posicaoId: int | None = None
    status: str | None = None
    preco: float | None = None
    media: float | None = None
    jogos: int | None = None


class Lesionado(BaseModel):
    dataColeta: str
    tmId: int
    jogadorId: int | None = None
    nome: str
    posicao: str | None = None
    clube: str | None = None
    lesao: str | None = None
    ate: str | None = None
    valorEur: float | None = None


class ArquivoPrivado(BaseModel):
    temporada: int
    jogadoresJogo: list[JogadorJogo]
    cartola: list[ScoutTemporada]
    jogosFotmob: list[JogoFotmob] = []
    chutes: list[Chute] = []
    posicoesTitulares: list[PosicaoTitular] = []
    eventos: list[EventoFotmob] = []
    statusCartola: list[StatusCartola] = []
    lesionados: list[Lesionado] = []
