# Contrato dos arquivos de dados

A API só lê arquivos `dados/temporada_AAAA.json`. Quem gera esses arquivos (hoje, o projeto de estatística) e a API ficam desacoplados: basta o arquivo seguir este formato.

```json
{
  "temporada": 2026,
  "fonte": "texto livre dizendo de onde vem",
  "rodadas": 38,
  "tabelaFinal": [
    {"posicao": 1, "clube": "Flamengo", "pontos": 82, "vitorias": 24, "empates": 10, "derrotas": 4, "saldoGols": 43}
  ],
  "chances": {
    "descricao": "texto livre",
    "series": [
      {"clube": "Palmeiras", "tipo": "titulo", "porRodada": [22.7, 23.2]}
    ]
  },
  "jogos": [
    {"id": 9001, "rodada": 1, "data": "2026-01-28", "hora": "16:00", "mandante": "Flamengo", "visitante": "Santos", "golsMandante": 2, "golsVisitante": 0,
     "arena": "Maracanã", "tecnicoMandante": null, "tecnicoVisitante": null, "formacaoMandante": null, "formacaoVisitante": null,
     "eloMandante": 1650.3, "eloVisitante": 1500.1, "estatMandante": {"chutes": 12, "posse": 55}, "estatVisitante": null, "publico": 40000, "renda": 2500000.0}
  ],
  "gols": [{"jogo": 9001, "clube": "Flamengo", "atleta": "Fulano", "minuto": "45+2", "tipo": null}],
  "cartoes": [{"jogo": 9001, "clube": "Santos", "atleta": "Beltrano", "minuto": "30", "cartao": "Amarelo"}],
  "escalacoes": [{"jogo": 9001, "clube": "Flamengo", "atleta": "Fulano", "numero": "9", "posicao": "F", "titular": true}],
  "cartola": [{"atleta": "Fulano", "clube": "Flamengo", "desarmes": 30.0, "faltasSofridas": 25.0}],
  "avaliacaoModelo": [
    {"versao": "Modelo", "recorte": "jogos com odds", "jogos": 341, "perdaLog": 0.996, "brier": 0.595, "acertoFavorito": 0.516}
  ]
}
```

Regras:
- `tipo` é `titulo` ou `rebaixamento`.
- `porRodada` tem `rodadas + 1` valores, em %, e o índice 0 vale antes da 1ª rodada.
- `pontos` é igual a `3 * vitorias + empates`.
- `jogos` tem `id` único; só `id`, `rodada`, `data`, clubes e placar são obrigatórios. Elo, estatísticas, público e o resto são nulos quando a fonte não informa. `gols` e `cartoes` apontam para um `id` existente (o atleta pode faltar).
- `escalacoes` (2024 em diante, a fonte tem 2026 só até a metade do campeonato e raros times com 10 ou 12 titulares) e `cartola` (2014 a 2025, sem 2021) são opcionais e valem `[]` quando não há dado.
- A API valida tudo isso ao subir: arquivo fora do contrato impede o serviço de iniciar.
- `versao` é `Modelo`, `Mercado`, `Combinado` ou `Ingênuo`.

## O que entra

Resultados e dados abertos: classificação, jogos, gols, cartões, estatísticas por clube, público e renda (Brasileirao_Dataset, CC BY 4.0), mais rating do modelo, probabilidades e medidas de acerto. Nada de escalação, árbitro, odds ou dados de FotMob, Cartola FC e Transfermarkt, cujas autorizações proíbem redistribuir. O arquivo de 2026 é o único com chances e avaliação. As temporadas de 2003 a 2025 têm tabela final e jogos, e nelas `chances.series` e `avaliacaoModelo` ficam vazios. `scripts/gerar_temporadas.py classificacao_hist.csv` gera a tabela final e `scripts/exportar_jogos.py PASTA_DOS_CSV brasileirao.db` acrescenta jogos, gols e cartões, e `scripts/exportar_complementos.py` acrescenta escalações e scouts do Cartola. Em 2003 um placar difere entre fontes e em 2005 houve jogos anulados e refeitos: a classificação calculada dos jogos não fecha com a tabela final desses dois anos.
