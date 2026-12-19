# brasileirao-api

API de leitura com o que o projeto de estatística do Brasileirão produz: classificação, chance de título e de rebaixamento rodada a rodada, e a avaliação do modelo contra o mercado de apostas. Python, FastAPI e Docker.

Serve só dados derivados. As bases brutas de terceiros ficam de fora de propósito.

## Endpoints

| Rota | O que devolve |
|---|---|
| `GET /saude` | estado do serviço e temporadas disponíveis |
| `GET /temporadas` | lista de temporadas, campeão e fonte |
| `GET /temporadas/{ano}/tabela?primeiros=N` | classificação final |
| `GET /temporadas/{ano}/chances?clube=&tipo=&rodada=` | chance em % por rodada, ou o valor de uma rodada |
| `GET /temporadas/{ano}/avaliacao?versao=` | perda logarítmica, Brier e acerto do favorito |
| `GET /docs` | documentação interativa (OpenAPI) |

Exemplo:

```bash
curl "localhost:8000/temporadas/2026/chances?clube=Palmeiras&rodada=21"
# [{"clube":"Palmeiras","tipo":"titulo","rodada":21,"chance":80.2}]
```

Erros vêm em português, com o código HTTP certo: 404 para temporada que não existe e 422 para parâmetro inválido. As respostas levam `Cache-Control` de uma hora.

## Rodar

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Com Docker:

```bash
docker build -t brasileirao-api .
docker run -p 8000:8000 brasileirao-api
```

A pasta de dados pode ser trocada com a variável `BRASILEIRAO_DADOS`. Os arquivos mudam sem reiniciar o servidor.

## Testes

```bash
pip install -r requirements-dev.txt
python -m unittest discover -s tests -t .
```

No GitHub, cada envio roda os testes, constrói a imagem Docker, sobe o contêiner e consulta `/saude`, e roda a [vistoria-publica](https://github.com/GiovanniKA/vistoria-publica).

## Dados

Formato dos arquivos e o que entra ou não: [docs/contrato-dados.md](docs/contrato-dados.md). Hoje só existe a temporada 2026, extraída do recap do projeto; gerar as demais direto do banco é o próximo passo.

## Licença

MIT, veja [LICENSE](LICENSE).

Feito com o [Claude Code](https://claude.com/claude-code): as decisões e as regras são minhas, e o código foi escrito com a IA.
