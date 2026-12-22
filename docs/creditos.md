# Créditos das fontes

| Fonte | Licença | O que entra |
|---|---|---|
| [adaoduque/Brasileirao_Dataset](https://github.com/adaoduque/Brasileirao_Dataset) | CC BY 4.0 | jogos, gols, cartões, estatísticas por clube, arena, técnicos, público e renda, súmulas e arbitragem (dados da CBF e de ge.globo.com) |
| [leeofernandes1980/brasileirao-dataset](https://github.com/leeofernandes1980/brasileirao-dataset) | sem licença declarada; uso confirmado pelo autor deste repositório | escalações de 2024 a 2026 (origem: Sofascore) |
| [henriquepgomide/caRtola](https://github.com/henriquepgomide/caRtola) | MIT, texto abaixo | scouts do Cartola FC por jogador e temporada, 2014 a 2025 (origem: API do Cartola FC); 2026 vem da própria API do Cartola FC |
| [dcaribou/transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets) | CC0 | jogadores da Série A, valor de mercado e histórico (origem: Transfermarkt) |
| [Wikipédia](https://pt.wikipedia.org) em português e inglês, páginas de cada edição da Série A | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.pt-br) | `dados/wikipedia.json`: artilheiros, público, trocas de técnico e vagas. O arquivo segue a mesma licença e traz o endereço da revisão usada em cada temporada |
| [Wikidata](https://www.wikidata.org) | CC0 | `dados/clubes.json` e `dados/estadios.json` |
| [Open-Meteo](https://open-meteo.com), com dados do ERA5 (Copernicus/ECMWF) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.pt-br) | clima na hora de cada jogo |

Os nomes dos clubes foram padronizados e os scouts, somados por temporada. Dois placares foram corrigidos com outras fontes (Brasiliense 2 x 2 Vasco em 2005, conforme Estadão e NetVasco; o STJD depois deu a vitória ao Vasco, o que aparece em `ajustePontos`) e o saldo de Athletico-PR e Criciúma em 2003 segue o 5 x 2 registrado pela BeSoccer. Dados do FotMob não entram no repositório: ficam na camada privada.

## Licença do caRtola

The MIT License (MIT)

Copyright (c) 2016 Henrique Pinto Gomide

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
