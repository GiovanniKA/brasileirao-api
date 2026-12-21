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
    {"rodada": 1, "data": "2026-01-28", "mandante": "Flamengo", "visitante": "Santos", "golsMandante": 2, "golsVisitante": 0, "eloMandante": 1650.3, "eloVisitante": 1500.1}
  ],
  "avaliacaoModelo": [
    {"versao": "Modelo", "recorte": "jogos com odds", "jogos": 341, "perdaLog": 0.996, "brier": 0.595, "acertoFavorito": 0.516}
  ]
}
```

Regras:
- `tipo` é `titulo` ou `rebaixamento`.
- `porRodada` tem `rodadas + 1` valores, em %, e o índice 0 vale antes da 1ª rodada.
- `pontos` é igual a `3 * vitorias + empates`.
- `jogos` tem placar e rating Elo antes do jogo (`eloMandante` e `eloVisitante` podem ser nulos se o modelo não cobre o jogo).
- A API valida tudo isso ao subir: arquivo fora do contrato impede o serviço de iniciar.
- `versao` é `Modelo`, `Mercado`, `Combinado` ou `Ingênuo`.

## O que entra

Só resultados derivados: classificação, placares, rating do modelo, probabilidades e medidas de acerto. Nada de escalação, árbitro, estádio ou odds. O arquivo de 2026 é o único com chances e avaliação. As temporadas de 2003 a 2025 têm tabela final e jogos, e nelas `chances.series` e `avaliacaoModelo` ficam vazios. `scripts/gerar_temporadas.py classificacao_hist.csv` gera a tabela final e `scripts/exportar_jogos.py brasileirao.db` acrescenta os jogos.
