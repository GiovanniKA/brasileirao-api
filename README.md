# brasileirao-api

API de leitura com o que o projeto de estatística do Brasileirão produz: classificação, chance de título e de rebaixamento rodada a rodada e avaliação do modelo contra o mercado de apostas. Python, FastAPI e Docker.

| Rota | O que devolve |
|---|---|
| `GET /saude` | estado do serviço e temporadas disponíveis |
| `GET /temporadas` | temporadas, campeão e fonte |
| `GET /temporadas/{ano}/tabela?primeiros=N` | classificação final |
| `GET /temporadas/{ano}/chances?clube=&tipo=&rodada=` | chance em % por rodada, ou o valor de uma rodada |
| `GET /temporadas/{ano}/avaliacao?versao=` | perda logarítmica, Brier e acerto do favorito |

```bash
curl "localhost:8000/temporadas/2026/chances?clube=Palmeiras&rodada=21"
# [{"clube":"Palmeiras","tipo":"titulo","rodada":21,"chance":80.2}]
```

A documentação interativa fica em `/docs`. Os erros vêm em português, com o código HTTP certo.

## Rodar e testar

```bash
pip install -r requirements.txt && uvicorn app.main:app --reload
docker build -t brasileirao-api . && docker run -p 8000:8000 brasileirao-api
pip install -r requirements-dev.txt && python -m unittest discover -s tests -t .
```

A pasta de dados troca com `BRASILEIRAO_DADOS`. A cada envio, o GitHub roda os testes, constrói a imagem, consulta `/saude` no contêiner e roda a [vistoria-publica](https://github.com/GiovanniKA/vistoria-publica).

## Dados

O formato dos arquivos está em [docs/contrato-dados.md](docs/contrato-dados.md). A tabela final vai de 2003 a 2026, e chances e avaliação do modelo existem só em 2026. As outras temporadas saem de `scripts/gerar_temporadas.py`.

## Licença

MIT, veja [LICENSE](LICENSE).

Feito em conjunto com o [Claude Code](https://claude.com/claude-code), usado como ferramenta de desenvolvimento.
