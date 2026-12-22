# Contrato dos arquivos de dados

A API lê um arquivo `dados/temporada_AAAA.json` por temporada e algumas listas gerais. Quem gera os arquivos e a API ficam desacoplados: basta seguir este formato.

```json
{
  "temporada": 2026,
  "fonte": "texto livre dizendo de onde vem",
  "rodadas": 38,
  "tabelaFinal": [
    {"posicao": 1, "clube": "Flamengo", "pontos": 82, "vitorias": 24, "empates": 10, "derrotas": 4, "saldoGols": 43, "ajustePontos": 0}
  ],
  "chances": {
    "descricao": "texto livre",
    "series": [
      {"clube": "Palmeiras", "tipo": "titulo", "porRodada": [22.7, 23.2]}
    ]
  },
  "jogos": [
    {"id": 9001, "rodada": 1, "data": "2026-01-28", "hora": "16:00", "mandante": "Flamengo", "visitante": "Santos", "golsMandante": 2, "golsVisitante": 0,
     "arena": "Maracanã", "estadio": "Q155174", "clima": {"temperatura": 27.1, "chuva": 0.0, "umidade": 70, "vento": 9.4}, "tecnicoMandante": null, "tecnicoVisitante": null, "formacaoMandante": null, "formacaoVisitante": null,
     "eloMandante": 1650.3, "eloVisitante": 1500.1, "estatMandante": {"chutes": 12, "posse": 55}, "estatVisitante": null, "publico": 40000, "renda": 2500000.0}
  ],
  "gols": [{"jogo": 9001, "clube": "Flamengo", "atleta": "Fulano", "minuto": "45+2", "tipo": null}],
  "cartoes": [{"jogo": 9001, "clube": "Santos", "atleta": "Beltrano", "minuto": "30", "cartao": "Amarelo"}],
  "escalacoes": [{"jogo": 9001, "clube": "Flamengo", "atleta": "Fulano", "numero": "9", "posicao": "F", "titular": true}],
  "cartola": [{"atleta": "Fulano", "clube": "Flamengo", "desarmes": 30.0, "faltasSofridas": 25.0}],
  "arbitragem": [{"jogo": 9001, "funcao": "arbitro", "nome": "Fulano"}],
  "avaliacaoModelo": [
    {"versao": "Modelo", "recorte": "jogos com odds", "jogos": 341, "perdaLog": 0.996, "brier": 0.595, "acertoFavorito": 0.516}
  ]
}
```

Regras:
- `tipo` é `titulo`, `g4`, `g6` ou `rebaixamento`.
- `porRodada` tem `rodadas + 1` valores, em %, e o índice 0 vale antes da 1ª rodada.
- `pontos` é igual a `3 * vitorias + empates + ajustePontos`. O ajuste são os pontos dados ou tirados pelo STJD em 2003, 2004, 2005, 2010 e 2013. Santa Cruz (2016) e Sport (2018) também perderam 3 pontos por atraso de salário, mas meses depois do campeonato e sem mudança na tabela publicada, por isso não entram.
- `estadio` é o `id` em `estadios.json`; `clima` é nulo quando não há local ou hora.
- `jogos` tem `id` único; só `id`, `rodada`, `data`, clubes e placar são obrigatórios. Elo, estatísticas, público e o resto são nulos quando a fonte não informa. `gols` e `cartoes` apontam para um `id` existente (o atleta pode faltar).
- `escalacoes` (2024 em diante, a fonte tem 2026 só até a metade do campeonato e raros times com 10 ou 12 titulares) e `cartola` (2014 a 2026, sem 2021) são opcionais e valem `[]` quando não há dado.
- `arbitragem` existe de 2018 em diante. Ficam fora das temporadas: `arbitros.json`, `elencos.json` (jogadores com valor de mercado), `clubes.json`, `estadios.json` e `wikipedia.json` (artilheiros, público, trocas de técnico e vagas).
- A API valida tudo isso ao subir: arquivo fora do contrato impede o serviço de iniciar.
- `versao` é `Modelo`, `Mercado`, `Combinado` ou `Ingênuo`.

## Como os arquivos nascem

1. `scripts/gerar_temporadas.py classificacao_hist.csv`: tabela final, com os ajustes do STJD.
2. `scripts/exportar_jogos.py PASTA_DOS_CSV brasileirao.db`: jogos, gols, cartões, arbitragem e `arbitros.json`.
3. `scripts/exportar_complementos.py` e `scripts/exportar_elencos.py`: escalações, scouts do Cartola e `elencos.json`.
4. `scripts/coleta/contexto.py`, `wikipedia_baixar.py` e `wikipedia_extrair.py`: baixam, numa pasta fora do repositório, clubes, estádios, clima e os complementos da Wikipédia. `scripts/juntar_complementos.py` leva o resultado para `dados/`.
5. `scripts/gerar_chances.py`: chances e avaliação do modelo a partir dos próprios jogos.

Cada fonte e sua licença estão em [creditos.md](creditos.md). Dados do FotMob ficam só na camada privada.
