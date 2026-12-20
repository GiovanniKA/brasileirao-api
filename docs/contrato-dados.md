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
  "avaliacaoModelo": [
    {"versao": "Modelo", "recorte": "jogos com odds", "jogos": 341, "perdaLog": 0.996, "brier": 0.595, "acertoFavorito": 0.516}
  ]
}
```

Regras:
- `tipo` é `titulo` ou `rebaixamento`.
- `porRodada` tem `rodadas + 1` valores, em %, e o índice 0 vale antes da 1ª rodada.
- `pontos` é igual a `3 * vitorias + empates`.
- `versao` é `Modelo`, `Mercado`, `Combinado` ou `Ingênuo`.

## O que entra e o que não entra

Só entram resultados derivados: classificação, probabilidades do modelo e medidas de acerto. Bases brutas de terceiros (estatísticas por jogador, odds, valores de mercado) não entram: as fontes não permitem redistribuí-las.

O arquivo de 2026 foi extraído do recap publicado da temporada e é o único com chances e avaliação do modelo. As temporadas de 2003 a 2025 têm só a tabela final: `scripts/gerar_temporadas.py classificacao_hist.csv` as gera, e nelas `chances.series` e `avaliacaoModelo` ficam vazios.
