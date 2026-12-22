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

    def test_tabela_por_rodada_fecha_com_a_tabela_final(self):
        divergentes = []
        for ano in dados.temporadas():
            t = dados.temporada(ano)
            calculada = {l["clube"]: (l["pontos"], l["saldoGols"]) for l in classificar(t["jogos"], t["rodadas"])}
            if calculada != {l["clube"]: (l["pontos"] - l["ajustePontos"], l["saldoGols"]) for l in t["tabelaFinal"]}:
                divergentes.append(ano)
        self.assertEqual(divergentes, [])

    def test_jogo_com_gols_e_cartoes(self):
        j = cliente.get("/v1/temporadas/2026/jogos?rodada=1").json()["itens"][0]
        d = cliente.get(f"/v1/temporadas/2026/jogos/{j['id']}").json()
        self.assertEqual(len(d["gols"]), d["golsMandante"] + d["golsVisitante"])
        self.assertEqual(cliente.get("/v1/temporadas/2026/jogos/1").status_code, 404)

    def test_artilheiros_gols_e_cartoes(self):
        a = cliente.get("/v1/temporadas/2026/artilheiros?primeiros=3").json()
        self.assertEqual(len(a), 3)
        self.assertGreaterEqual(a[0]["gols"], a[1]["gols"])
        g = cliente.get(f"/v1/temporadas/2026/gols?atleta={a[0]['atleta']}&limite=1").json()
        self.assertGreaterEqual(g["total"], a[0]["gols"])
        c = cliente.get("/v1/temporadas/2026/cartoes?clube=flamengo&limite=2").json()
        self.assertTrue(c["total"] > 0 and all(x["clube"] == "Flamengo" for x in c["itens"]))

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


class Privado(unittest.TestCase):
    def test_sem_pasta_privada_da_404_e_com_pasta_serve_sem_cache_publico(self):
        self.assertEqual(cliente.get("/v1/privado/temporadas/2026/jogadores").status_code, 404)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "privado_2026.json").write_text(json.dumps({
                "temporada": 2026,
                "jogadoresJogo": [{"jogo": 1, "rodada": 1, "data": "2026-01-28", "nome": "Fulano", "time": "Vasco da Gama", "goals": 1.0}],
                "cartola": [{"atleta": "Fulano", "clube": "Vasco", "desarmes": 3.0}],
                "jogosFotmob": [{"jogo": 1, "jogoApi": 9170, "rodada": 1, "data": "2026-01-28", "mandante": "Vasco", "visitante": "Santos"}],
                "chutes": [{"jogo": 1, "clube": "Vasco", "nome": "João", "x": 90.0, "y": 34.0, "xg": 0.3}],
                "statusCartola": [{"rodada": 2, "atletaId": 7, "apelido": "Zé", "clube": "Santos"}]}))
            antigo, dados.PRIVADA = dados.PRIVADA, tmp
            try:
                r = cliente.get("/v1/privado/temporadas/2026/jogadores?clube=vasco&atleta=ful")
                self.assertEqual((r.json()["total"], r.headers["cache-control"]), (1, "private, no-store"))
                self.assertEqual(cliente.get("/v1/privado/temporadas/2026/scouts?clube=flamengo").json()["total"], 0)
                self.assertEqual(cliente.get("/v1/privado/temporadas/2025/scouts").status_code, 404)
                self.assertNotIn("access-control-allow-origin", r.headers)
                totais = {u: cliente.get(f"/v1/privado/temporadas/2026/{u}").json()["total"] for u in
                          ("jogos?clube=santos", "chutes?atleta=joao&jogo=1", "chutes?clube=santos", "situacao?atleta=ze", "eventos", "posicoes", "lesionados")}
                self.assertEqual(list(totais.values()), [1, 1, 0, 1, 0, 0, 0])
            finally:
                dados.PRIVADA = antigo


class Complementos(unittest.TestCase):
    def test_escalacao_do_jogo_e_filtros(self):
        j = cliente.get("/v1/temporadas/2025/jogos?rodada=1").json()["itens"][0]
        d = cliente.get(f"/v1/temporadas/2025/jogos/{j['id']}").json()
        self.assertTrue(len(d["escalacoes"]) >= 22)
        self.assertIn(sum(e["titular"] for e in d["escalacoes"]), range(20, 25))  # a fonte tem raros times com 10 ou 12 titulares
        pagina = cliente.get(f"/v1/temporadas/2025/escalacoes?jogo={j['id']}&clube={j['mandante']}").json()
        self.assertTrue(pagina["total"] >= 11 and all(e["clube"] == j["mandante"] for e in pagina["itens"]))
        self.assertEqual(cliente.get("/v1/temporadas/2020/escalacoes").json()["total"], 0)

    def test_cartola_publico_ate_2025(self):
        self.assertTrue(cliente.get("/v1/temporadas/2018/cartola?clube=flamengo").json()["total"] > 10)
        self.assertTrue(cliente.get("/v1/temporadas/2026/cartola").json()["total"] > 0)
        self.assertEqual(cliente.get("/v1/temporadas/2021/cartola").json()["total"], 0)


class Arbitragem(unittest.TestCase):
    def test_jogo_traz_a_arbitragem_e_a_lista_de_arbitros(self):
        j = cliente.get("/v1/temporadas/2025/jogos?rodada=1").json()["itens"][0]
        d = cliente.get(f"/v1/temporadas/2025/jogos/{j['id']}").json()
        self.assertTrue(j["arbitro"] and "arbitro" in {o["funcao"] for o in d["arbitragem"]})
        a = cliente.get("/v1/arbitros?limite=2").json()
        self.assertTrue(a["total"] > 100 and a["itens"][0]["jogosComoArbitro"] >= a["itens"][1]["jogosComoArbitro"])
        self.assertEqual(cliente.get("/v1/arbitros?nome=zzzz").json()["total"], 0)

    def test_placar_corrigido_de_2005(self):
        j = [j for j in cliente.get("/v1/temporadas/2005/jogos?clube=vasco&rodada=1").json()["itens"] if j["visitante"] == "Vasco"][0]
        self.assertEqual((j["golsMandante"], j["golsVisitante"]), (2, 2))


class Elencos(unittest.TestCase):
    def test_elencos_filtros_e_historico(self):
        e = cliente.get("/v1/elencos?clube=flamengo&limite=3").json()
        self.assertTrue(e["total"] > 10 and all(j["clube"] == "Flamengo" for j in e["itens"]))
        self.assertGreaterEqual(e["itens"][0]["valorAtual"], e["itens"][1]["valorAtual"])
        um = cliente.get(f"/v1/elencos/{e['itens'][0]['id']}").json()
        self.assertTrue(um["valores"] and um["valorMaximo"] >= um["valorAtual"])
        self.assertEqual(cliente.get("/v1/elencos/1").status_code, 404)


if __name__ == "__main__":
    unittest.main()
