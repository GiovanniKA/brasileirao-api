# brasileirao-api

API de leitura sobre o Brasileirão Série A de 2003 a 2026: tabelas, jogos, gols, cartões, escalações, arbitragem, estádios, clima, público, valores de mercado e, com modelo próprio, a chance de título, G4 e rebaixamento depois de cada rodada. Python, FastAPI e Docker.

| Rota (prefixo `/v1`) | O que devolve |
|---|---|
| `GET /saude` | estado, versão e temporadas disponíveis (sem prefixo) |
| `GET /temporadas` | temporadas, campeão e fonte |
| `GET /temporadas/{ano}/tabela?primeiros=N` | classificação final, com os pontos do STJD, vagas e rebaixados |
| `GET /temporadas/{ano}/rodadas/{n}?mando=` | classificação depois da rodada n, geral, só em casa ou só fora |
| `GET /temporadas/{ano}/jogos?clube=&rodada=&limite=&inicio=` | placar, arena, técnicos, estatísticas dos clubes, público, clima e Elo antes do jogo, paginados |
| `GET /temporadas/{ano}/jogos/{id}` | um jogo com gols, cartões, escalação e arbitragem |
| `GET /temporadas/{ano}/gols` e `/cartoes` | gols e cartões por jogador, com filtro por clube e nome (a partir de 2014) |
| `GET /temporadas/{ano}/escalacoes?jogo=&clube=&atleta=` | quem jogou e quem foi titular (2024 em diante) |
| `GET /temporadas/{ano}/cartola?clube=&atleta=` | scouts do Cartola FC somados na temporada (2014 a 2026, sem 2021) |
| `GET /temporadas/{ano}/artilheiros?primeiros=N` | artilheiros da temporada, sem gols contra (antes de 2014, só os primeiros) |
| `GET /atletas?nome=&clube=` | gols e cartões de cada jogador somados desde 2014, maiores artilheiros primeiro (homônimos vêm juntos) |
| `GET /temporadas/{ano}/publico` | total, média e média por mandante |
| `GET /temporadas/{ano}/tecnicos?clube=` | trocas de técnico (sem 2005 a 2007) |
| `GET /temporadas/{ano}/chances?clube=&tipo=&rodada=` | chance em % por rodada: `titulo`, `g4`, `g6` ou `rebaixamento` (2006 em diante) |
| `GET /temporadas/{ano}/avaliacao?versao=` | perda logarítmica, Brier e acerto do favorito (2006 em diante) |
| `GET /arbitros` | árbitros de 2018 em diante, com jogos e cartões; a arbitragem de cada jogo vem em `/jogos/{id}` |
| `GET /elencos` e `GET /elencos/{id}` | jogadores da Série A com valor de mercado e histórico de valores |
| `GET /clubes` e `GET /clubes/{nome}` | cidade, fundação, títulos e posição, pontos e Elo final em cada temporada |
| `GET /confrontos?clube=&adversario=&mando=` | retrospecto entre dois clubes, com todas as partidas |
| `GET /estadios?nome=&uf=` | cidade, coordenadas, capacidade e apelidos de cada estádio |

```bash
curl "localhost:8000/v1/temporadas/2009/chances?clube=flamengo&tipo=titulo&rodada=30"
# [{"clube":"Flamengo","tipo":"titulo","rodada":30,"chance":3.5}]   e foi campeão
```

A documentação interativa fica em `/docs`. Nomes podem vir sem acento (`clube=gremio`), e um clube que não existe dá 404 com sugestões. Os erros vêm em português, no formato `{"detalhe": "..."}`, com o código HTTP certo. As rotas sem `/v1` seguem funcionando, mas estão obsoletas.

Respostas são comprimidas, têm `ETag` (o `If-None-Match` devolve 304), CORS aberto para leitura, cabeçalhos de segurança e `X-Request-Id`, e cada pedido é registrado no log. O limite padrão é de 120 pedidos por minuto por IP; mude com `BRASILEIRAO_LIMITE_POR_MINUTO` (0 desliga). O contador fica na memória de um processo; atrás de um proxy, rode o uvicorn com `--proxy-headers` para ver o IP real.

## Rodar e testar

```bash
pip install -r requirements.txt && uvicorn app.main:app --reload
docker build -t brasileirao-api . && docker run -p 8000:8000 brasileirao-api
pip install -r requirements-dev.txt && coverage run -m unittest discover -s tests -t . && coverage report --include='app/*'
```

A pasta de dados troca com `BRASILEIRAO_DADOS`. A cada envio, o GitHub roda os testes, constrói a imagem, consulta `/saude` no contêiner e roda a [vistoria-publica](https://github.com/GiovanniKA/vistoria-publica).

## O modelo

Depois de cada rodada, 10 mil simulações dos jogos que faltam: a diferença de Elo vira média de gols e o Elo muda a cada jogo simulado. A ligação entre Elo e gols é ajustada só com temporadas anteriores. O modelo vence o palpite pelas médias históricas nas 21 temporadas, de 2006 a 2026, e as chances são calibradas:

| Chance dada | Título: aconteceu | Rebaixamento: aconteceu |
|---|---|---|
| 10 a 20% | 16% | 15% |
| 30 a 40% | 35% | 34% |
| 70 a 80% | 71% | 70% |
| 90 a 100% | 98% | 98% |

O ritmo do Elo, o mando e a penalidade de quem já caiu foram escolhidos olhando todos os anos, e a força do time em uma rodada pode incluir um jogo de copa disputado logo depois dela. Para refazer: `python scripts/gerar_chances.py` (precisa de numpy).

## Dados

O formato está em [docs/contrato-dados.md](docs/contrato-dados.md), e a API recusa subir se um arquivo fugir dele. Tabela e jogos vão de 2003 a 2026; gols, cartões e técnicos de cada jogo, desde 2014; estatísticas por clube, desde 2015; público, renda e arbitragem de cada jogo, desde 2018. O clima na hora do início (temperatura, chuva, umidade e vento) existe para todos os jogos menos um e é estimado por modelo para o local do estádio (ou para a cidade, em 48 jogos), não medido nele. As fontes e licenças de cada parte estão em [docs/creditos.md](docs/creditos.md).

A tabela final segue a oficial, com os pontos que o STJD deu ou tirou em `ajustePontos` (como em 2013, quando a Portuguesa caiu no lugar do Fluminense). A tabela por rodada e as chances contam só o que aconteceu em campo.

## Dados privados

Estatística detalhada por jogador (FotMob), situação antes da rodada (Cartola FC) e lesionados (Transfermarkt) são só para uso pessoal, sem redistribuir, e não estão no repositório nem na imagem. Quem tem os arquivos gera uma pasta fora do Git com `scripts/exportar_privado.py` e aponta `BRASILEIRAO_DADOS_PRIVADOS` para ela. Só então respondem as rotas `/v1/privado/temporadas/{ano}/`: `jogadores`, `scouts`, `jogos` (com xG), `chutes`, `posicoes`, `eventos`, `situacao` e `lesionados`.

## Licença

O código é MIT, veja [LICENSE](LICENSE). Os dados seguem as licenças das fontes, em [docs/creditos.md](docs/creditos.md).

Feito em conjunto com o [Claude Code](https://claude.com/claude-code), usado como ferramenta de desenvolvimento.
