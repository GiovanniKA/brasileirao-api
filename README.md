# brasileirao-api

API de leitura com o que o projeto de estatística do Brasileirão produz: classificação, chance de título e de rebaixamento rodada a rodada, e avaliação do modelo contra o mercado de apostas. Python, FastAPI e Docker. Serve só dados derivados; bases brutas de terceiros ficam de fora de propósito.

| Rota | O que devolve |
|---|---|
| `GET /saude` | estado do serviço e temporadas disponíveis |
| `GET /temporadas` | temporadas, campeão e fonte |
| `GET /temporadas/{ano}/tabela?primeiros=N` | classificação final |
| `GET /temporadas/{ano}/chances?clube=&tipo=&rodada=` | chance em % por rodada, ou o valor de uma rodada |
| `GET /temporadas/{ano}/avaliacao?versao=` | perda logarítmica, Brier e acerto do favorito |
| `GET /docs` | documentação interativa (OpenAPI) |

```bash
curl "localhost:8000/temporadas/2026/chances?clube=Palmeiras&rodada=21"
# [{"clube":"Palmeiras","tipo":"titulo","rodada":21,"chance":80.2}]
```

Erros vêm em português com o código HTTP certo (404 para temporada inexistente, 422 para parâmetro inválido) e as respostas levam `Cache-Control` de uma hora.

## Rodar e testar

```bash
pip install -r requirements.txt && uvicorn app.main:app --reload
docker build -t brasileirao-api . && docker run -p 8000:8000 brasileirao-api
pip install -r requirements-dev.txt && python -m unittest discover -s tests -t .
```

A pasta de dados troca com `BRASILEIRAO_DADOS` e os arquivos mudam sem reiniciar. A cada envio, o GitHub roda os testes, constrói a imagem, sobe o contêiner e consulta `/saude`, e roda a [vistoria-publica](https://github.com/GiovanniKA/vistoria-publica).

## Dados

Formato dos arquivos e o que entra ou não: [docs/contrato-dados.md](docs/contrato-dados.md). A tabela final vai de 2003 a 2026; chances e avaliação do modelo existem só em 2026. As demais temporadas saem de `scripts/gerar_temporadas.py`.

## Licença

MIT, veja [LICENSE](LICENSE).

Feito em conjunto com o [Claude Code](https://claude.com/claude-code), usado como ferramenta de desenvolvimento.
