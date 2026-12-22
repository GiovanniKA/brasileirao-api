# brasileirao-api

API de leitura sobre o Brasileirão Série A de 2003 a 2026: tabelas, jogos, gols, cartões, escalações, arbitragem, valores de mercado e, do projeto de estatística, chance de título e de rebaixamento rodada a rodada e avaliação do modelo contra o mercado de apostas. Python, FastAPI e Docker.

| Rota (prefixo `/v1`) | O que devolve |
|---|---|
| `GET /saude` | estado, versão e temporadas disponíveis (sem prefixo) |
| `GET /temporadas` | temporadas, campeão e fonte |
| `GET /temporadas/{ano}/tabela?primeiros=N` | classificação final |
| `GET /temporadas/{ano}/rodadas/{n}` | classificação depois da rodada n, de 2003 a 2026 |
| `GET /temporadas/{ano}/jogos?clube=&rodada=&limite=&inicio=` | placar, arena, técnicos, estatísticas dos clubes, público e Elo antes do jogo, paginados |
| `GET /temporadas/{ano}/jogos/{id}` | um jogo com gols, cartões, escalação e arbitragem |
| `GET /temporadas/{ano}/gols` e `/cartoes` | gols e cartões por jogador, com filtro por clube e nome (a partir de 2014) |
| `GET /temporadas/{ano}/escalacoes?jogo=&clube=&atleta=` | quem jogou e quem foi titular (2024 em diante) |
| `GET /temporadas/{ano}/cartola?clube=&atleta=` | scouts do Cartola FC somados na temporada (2014 a 2026, sem 2021) |
| `GET /temporadas/{ano}/artilheiros?primeiros=N` | artilheiros da temporada, sem gols contra |
| `GET /temporadas/{ano}/chances?clube=&tipo=&rodada=` | chance em % por rodada (só 2026) |
| `GET /temporadas/{ano}/avaliacao?versao=` | perda logarítmica, Brier e acerto do favorito (só 2026) |
| `GET /arbitros` | árbitros de 2018 em diante, com jogos e cartões; a arbitragem de cada jogo vem em `/jogos/{id}` |
| `GET /elencos` e `GET /elencos/{id}` | jogadores da Série A com valor de mercado e histórico de valores |
| `GET /clubes` e `GET /clubes/{nome}` | títulos e posição, pontos e Elo final em cada temporada |

```bash
curl "localhost:8000/v1/temporadas/2026/chances?clube=Palmeiras&rodada=21"
# [{"clube":"Palmeiras","tipo":"titulo","rodada":21,"chance":80.2}]
```

A documentação interativa fica em `/docs`. Os erros vêm em português, no formato `{"detalhe": "..."}`, com o código HTTP certo. As rotas sem `/v1` seguem funcionando, mas estão obsoletas.

Respostas têm `ETag` (o `If-None-Match` devolve 304), cabeçalhos de segurança e `X-Request-Id`, e cada pedido é registrado no log. O limite padrão é de 120 pedidos por minuto por IP; mude com `BRASILEIRAO_LIMITE_POR_MINUTO` (0 desliga). O contador fica na memória de um processo.

## Rodar e testar

```bash
pip install -r requirements.txt && uvicorn app.main:app --reload
docker build -t brasileirao-api . && docker run -p 8000:8000 brasileirao-api
pip install -r requirements-dev.txt && coverage run -m unittest discover -s tests -t . && coverage report --include='app/*'
```

A pasta de dados troca com `BRASILEIRAO_DADOS`. A cada envio, o GitHub roda os testes, constrói a imagem, consulta `/saude` no contêiner e roda a [vistoria-publica](https://github.com/GiovanniKA/vistoria-publica).

## Dados privados

O FotMob autorizou a coleta só para uso pessoal, sem redistribuir. Por isso a estatística por jogador dele não está no repositório nem na imagem. Quem coletou gera uma pasta fora do Git com `scripts/exportar_privado.py` e aponta `BRASILEIRAO_DADOS_PRIVADOS` para ela. Só então existem `GET /v1/privado/temporadas/{ano}/jogadores` (FotMob, por jogo) e `/scouts` (Cartola, coletado direto da API); sem a pasta, respondem 404. A coleta tem limite de 400 jogos por dia e para ao primeiro 403.

## Dados

O formato dos arquivos está em [docs/contrato-dados.md](docs/contrato-dados.md). Tabela final e jogos vão de 2003 a 2026 (gols e cartões desde 2014, estatísticas por clube desde 2015, público e renda desde 2018), e chances e avaliação do modelo existem só em 2026. A API recusa subir se um arquivo fugir do contrato.

Jogos, gols, cartões, estatísticas por clube, arena, técnicos e público vêm do [Brasileirao_Dataset](https://github.com/adaoduque/Brasileirao_Dataset), sob [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.pt-br), com os nomes dos clubes padronizados. Escalações, scouts do Cartola e valores de mercado vêm de outros repositórios abertos, listados em [docs/creditos.md](docs/creditos.md). Elo e chances são do modelo próprio. A tabela rodada a rodada fecha com a classificação final em todas as temporadas.

## Licença

O código é MIT, veja [LICENSE](LICENSE). Os dados seguem as licenças das fontes, em [docs/creditos.md](docs/creditos.md).

Feito em conjunto com o [Claude Code](https://claude.com/claude-code), usado como ferramenta de desenvolvimento.
