import json
import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import dados, protecao
from app.main import app, classificar

cliente = TestClient(app)


class Rotas(unittest.TestCase):
    def test_v1_e_rotas_antigas_dao_o_mesmo(self):
        self.assertEqual(cliente.get("/v1/temporadas/2026/tabela").json(), cliente.get("/temporadas/2026/tabela").json())
        self.assertTrue(cliente.get("/openapi.json").json()["paths"]["/temporadas"]["get"]["deprecated"])

    def test_tabela_por_rodada_fecha_com_a_tabela_final_em_todas_as_temporadas(self):
        for ano in dados.temporadas():
            t = dados.temporada(ano)
            calculada = [(l["clube"], l["pontos"], l["saldoGols"]) for l in classificar(t["jogos"], t["rodadas"])]
            self.assertEqual(calculada, [(l["clube"], l["pontos"], l["saldoGols"]) for l in t["tabelaFinal"]], ano)

    def test_rodada_no_meio_e_fora_do_alcance(self):
        linhas = cliente.get("/v1/temporadas/2026/rodadas/10").json()
        self.assertEqual({l["jogos"] for l in linhas}, {10})
        self.assertEqual(cliente.get("/v1/temporadas/2026/rodadas/39").status_code, 404)
        self.assertEqual(cliente.get("/v1/temporadas/2003/rodadas/46").status_code, 200)

    def test_jogos_filtra_e_pagina(self):
        r = cliente.get("/v1/temporadas/2026/jogos?clube=flamengo&limite=5&inicio=0").json()
        self.assertEqual((r["total"], len(r["itens"])), (38, 5))
        self.assertTrue(all("Flamengo" in (j["mandante"], j["visitante"]) for j in r["itens"]))
        self.assertEqual(len(cliente.get("/v1/temporadas/2026/jogos?rodada=1").json()["itens"]), 10)
        self.assertEqual(cliente.get("/v1/temporadas/2026/jogos?limite=501").status_code, 422)

    def test_clubes(self):
        flamengo = cliente.get("/v1/clubes/FLAMENGO").json()
        self.assertEqual((flamengo["clube"], flamengo["temporadas"], flamengo["titulos"]), ("Flamengo", 24, 5))
        self.assertEqual(flamengo["historico"][-1]["posicao"], 1)
        self.assertEqual(cliente.get("/v1/clubes/Inexistente").status_code, 404)
        self.assertIn("Flamengo", [c["clube"] for c in cliente.get("/v1/clubes").json()])

    def test_erros_em_portugues_com_chave_detalhe(self):
        self.assertIn("detalhe", cliente.get("/v1/temporadas/2026/chances?rodada=abc").json())
        r = cliente.get("/v1/temporadas/2003/chances?rodada=46")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(cliente.get("/v1/temporadas/2026/chances?rodada=39").status_code, 404)


class Protecao(unittest.TestCase):
    def test_etag_devolve_304(self):
        r = cliente.get("/v1/temporadas")
        r2 = cliente.get("/v1/temporadas", headers={"If-None-Match": r.headers["etag"]})
        self.assertEqual((r2.status_code, r2.content), (304, b""))

    def test_request_id_e_limite(self):
        self.assertEqual(cliente.get("/saude", headers={"X-Request-Id": "abc"}).headers["x-request-id"], "abc")
        limite, protecao.LIMITE = protecao.LIMITE, 2
        protecao._janelas.clear()
        try:
            codigos = [cliente.get("/v1/temporadas").status_code for _ in range(3)]
            self.assertEqual(codigos, [200, 200, 429])
            self.assertEqual(cliente.get("/saude").status_code, 200)  # saúde nunca é limitada
        finally:
            protecao.LIMITE = limite
            protecao._janelas.clear()


class Contrato(unittest.TestCase):
    def _com_arquivo(self, alterar):
        with tempfile.TemporaryDirectory() as tmp:
            antigo, dados.PASTA = dados.PASTA, Path(tmp)
            try:
                t = json.loads((antigo / "temporada_2026.json").read_text(encoding="utf-8"))
                alterar(t)
                (Path(tmp) / "temporada_2026.json").write_text(json.dumps(t))
                dados.validar_tudo()
            finally:
                dados.PASTA = antigo

    def test_pontos_errados_derrubam_a_subida(self):
        with self.assertRaises(ValidationError):
            self._com_arquivo(lambda t: t["tabelaFinal"][0].update(pontos=1))

    def test_serie_com_tamanho_errado_derruba_a_subida(self):
        with self.assertRaises(ValidationError):
            self._com_arquivo(lambda t: t["chances"]["series"][0]["porRodada"].pop())

    def test_arquivo_valido_passa(self):
        self._com_arquivo(lambda t: None)

    def test_arquivo_quebrado_vira_500_em_portugues(self):
        with tempfile.TemporaryDirectory() as tmp:
            antigo, dados.PASTA = dados.PASTA, Path(tmp)
            try:
                (Path(tmp) / "temporada_2030.json").write_text("{}")
                r = TestClient(app, raise_server_exceptions=False).get("/v1/temporadas/2030/tabela")
                self.assertEqual((r.status_code, "contrato" in r.json()["detalhe"]), (500, True))
            finally:
                dados.PASTA = antigo


if __name__ == "__main__":
    unittest.main()
