import json
import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app import dados
from app.main import app

cliente = TestClient(app)


class Leitura(unittest.TestCase):
    def test_saude_e_temporadas(self):
        saude = cliente.get("/saude").json()
        self.assertEqual((saude["estado"], saude["temporadas"]), ("ok", list(range(2003, 2027))))
        t = {x["temporada"]: x for x in cliente.get("/temporadas").json()}
        self.assertEqual((t[2026]["campeao"], t[2026]["rodadas"]), ("Flamengo", 38))
        self.assertEqual((t[2003]["campeao"], t[2003]["rodadas"]), ("Cruzeiro", 46))

    def test_temporada_antiga_so_tem_tabela(self):
        tabela = cliente.get("/temporadas/2016/tabela").json()
        self.assertEqual((len(tabela), tabela[0]["clube"], tabela[0]["pontos"]), (20, "Palmeiras", 80))
        self.assertTrue(all(l["pontos"] == 3 * l["vitorias"] + l["empates"] for l in tabela))
        self.assertEqual(cliente.get("/temporadas/2016/chances").json(), [])
        self.assertEqual(cliente.get("/temporadas/2016/avaliacao").json(), [])

    def test_tabela_completa_e_consistente(self):
        r = cliente.get("/temporadas/2026/tabela")
        linhas = r.json()
        self.assertEqual(len(linhas), 20)
        self.assertEqual([l["posicao"] for l in linhas], list(range(1, 21)))
        for l in linhas:
            self.assertEqual(l["jogos"], 38)
            self.assertEqual(l["pontos"], 3 * l["vitorias"] + l["empates"])
        self.assertEqual(linhas[0]["clube"], "Flamengo")
        self.assertEqual(r.headers["cache-control"], "public, max-age=3600")
        self.assertEqual(r.headers["x-content-type-options"], "nosniff")

    def test_tabela_primeiros(self):
        self.assertEqual([l["clube"] for l in cliente.get("/temporadas/2026/tabela?primeiros=3").json()],
                         ["Flamengo", "Palmeiras", "Cruzeiro"])
        self.assertEqual(cliente.get("/temporadas/2026/tabela?primeiros=0").status_code, 422)

    def test_chances_por_clube_e_rodada(self):
        series = cliente.get("/temporadas/2026/chances?clube=palmeiras&tipo=titulo").json()
        self.assertEqual(len(series), 1)
        self.assertEqual(len(series[0]["porRodada"]), 39)
        ponto = cliente.get("/temporadas/2026/chances?clube=Palmeiras&rodada=21").json()
        self.assertEqual(ponto, [{"clube": "Palmeiras", "tipo": "titulo", "rodada": 21, "chance": 80.2}])
        self.assertEqual(cliente.get("/temporadas/2026/chances?clube=Corinthians&rodada=38").json()[0]["chance"], 0)
        self.assertEqual(cliente.get("/temporadas/2026/chances?rodada=39").status_code, 404)
        self.assertEqual(cliente.get("/temporadas/2026/chances?tipo=rebaixamento").json().__len__(), 3)

    def test_avaliacao_filtra_por_versao(self):
        linhas = cliente.get("/temporadas/2026/avaliacao?versao=Mercado").json()
        self.assertTrue(linhas and all(l["versao"] == "Mercado" for l in linhas))
        modelo = [l for l in cliente.get("/temporadas/2026/avaliacao").json() if l["versao"] == "Modelo" and l["recorte"] == "jogos com odds"][0]
        self.assertEqual((modelo["jogos"], modelo["perdaLog"]), (341, 0.996))

    def test_temporada_inexistente(self):
        r = cliente.get("/temporadas/1999/tabela")
        self.assertEqual(r.status_code, 404)
        self.assertIn("2026", r.json()["detalhe"])


class Pasta(unittest.TestCase):
    def test_pasta_de_dados_configuravel_e_relida_quando_muda(self):
        with tempfile.TemporaryDirectory() as tmp:
            antigo, dados.PASTA = dados.PASTA, Path(tmp)
            try:
                self.assertEqual(dados.temporadas(), [])
                arquivo = Path(tmp) / "temporada_2030.json"
                modelo = json.loads((antigo / "temporada_2026.json").read_text(encoding="utf-8"))
                arquivo.write_text(json.dumps(dict(modelo, fonte="um")))
                self.assertEqual(dados.temporada(2030)["fonte"], "um")
                arquivo.write_text(json.dumps(dict(modelo, fonte="dois")))
                os.utime(arquivo, (1, 1_900_000_000))
                self.assertEqual(dados.temporada(2030)["fonte"], "dois")
            finally:
                dados.PASTA = antigo


if __name__ == "__main__":
    unittest.main()
