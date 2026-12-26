import unittest

from fastapi.testclient import TestClient

from app import dados
from app.main import app

cliente = TestClient(app)


def pegar(rota: str):
    return cliente.get(f"/v1{rota}").json()


class TabelaOficial(unittest.TestCase):
    def test_pontos_do_stjd_entram_na_tabela_final(self):
        t = {l["clube"]: l for l in pegar("/temporadas/2013/tabela")}
        self.assertEqual((t["Portuguesa"]["posicao"], t["Portuguesa"]["pontos"], t["Portuguesa"]["ajustePontos"]), (17, 44, -4))
        self.assertEqual((t["Fluminense"]["posicao"], t["Fluminense"]["rebaixado"]), (15, False))
        self.assertEqual(pegar("/temporadas/2004/tabela")[17]["clube"], "São Caetano")
        self.assertEqual(pegar("/temporadas/2005/tabela")[21]["clube"], "Brasiliense")
        self.assertEqual(pegar("/temporadas/2026/tabela")[14]["clube"], "Mirassol")  # empatou com o Grêmio até nos vermelhos

    def test_rebaixados_batem_com_as_ultimas_posicoes(self):
        for ano in dados.temporadas():
            linhas = pegar(f"/temporadas/{ano}/tabela")
            quantos = 2 if ano == 2003 else 4
            self.assertEqual([l["rebaixado"] for l in linhas], [False] * (len(linhas) - quantos) + [True] * quantos, ano)


class Chances(unittest.TestCase):
    def test_somam_100_por_vaga_e_terminam_no_resultado_de_campo(self):
        for ano in range(2006, 2027):
            t = dados.temporada(ano)
            for tipo, vagas in (("titulo", 1), ("g4", 4), ("g6", 6), ("rebaixamento", 4)):
                series = [s["porRodada"] for s in t["chances"]["series"] if s["tipo"] == tipo]
                self.assertEqual(len(series), 20)
                for valores in zip(*series):
                    self.assertAlmostEqual(sum(valores), 100 * vagas, delta=1.5)
                self.assertEqual(sorted(s[-1] for s in series), [0] * (20 - vagas) + [100] * vagas, (ano, tipo))

    def test_modelo_vence_o_palpite_ingenuo_em_toda_temporada(self):
        for ano in range(2006, 2026):
            perda = {l["versao"]: l["perdaLog"] for l in pegar(f"/temporadas/{ano}/avaliacao")}
            self.assertLess(perda["Modelo"], perda["Ingênuo"], ano)


class Busca(unittest.TestCase):
    def test_sem_acento_e_clube_inexistente(self):
        self.assertEqual(pegar("/temporadas/2026/jogos?clube=gremio")["total"], 38)
        self.assertGreater(pegar("/temporadas/2026/gols?clube=sao paulo")["total"], 0)
        r = cliente.get("/v1/temporadas/2026/jogos?clube=atletico")
        self.assertEqual((r.status_code, "Atlético-GO, Atlético-MG" in r.json()["detalhe"]), (404, True))
        self.assertEqual(cliente.get("/v1/temporadas/2026/cartola?clube=xyz").status_code, 404)

    def test_erros_do_servidor_tambem_em_portugues(self):
        self.assertEqual(pegar("/nada")["detalhe"], "Rota não encontrada. Veja /docs.")
        r = cliente.post("/v1/temporadas")
        self.assertEqual((r.status_code, r.headers["allow"], "GET" in r.json()["detalhe"]), (405, "GET", True))
        self.assertEqual(pegar("/temporadas/2026/tabela?primeiros=0")["detalhe"], "primeiros: deve ser no mínimo 1")
        self.assertIn("'titulo'", pegar("/temporadas/2026/chances?tipo=x")["detalhe"])


class Contexto(unittest.TestCase):
    def test_atletas_somam_o_mesmo_que_as_listas_de_cada_temporada(self):
        r = pegar("/atletas?nome=gabriel barbosa")["itens"][0]
        listas = {k: [e for ano in dados.temporadas() for e in dados.temporada(ano)[k] if e["atleta"] == "Gabriel Barbosa"] for k in ("gols", "cartoes")}
        self.assertEqual(r["gols"], sum(g["tipo"] != "Gol Contra" for g in listas["gols"]))
        self.assertEqual(r["amarelos"] + r["vermelhos"], len(listas["cartoes"]))
        self.assertEqual(r["gols"], sum(l["gols"] for l in r["temporadas"]))
        self.assertEqual({l["clube"] for l in pegar("/atletas?nome=gabriel barbosa&clube=cruzeiro")["itens"][0]["temporadas"]}, {"Cruzeiro"})
        gols = [a["gols"] for a in pegar("/atletas?limite=50")["itens"]]
        self.assertEqual(gols, sorted(gols, reverse=True))
        self.assertEqual(pegar("/atletas?nome=ninguem com esse nome"), {"total": 0, "itens": []})

    def test_clima_cobre_quase_todos_os_jogos_com_valores_possiveis(self):
        jogos = [j for ano in dados.temporadas() for j in dados.temporada(ano)["jogos"]]
        climas = [j["clima"] for j in jogos if j["clima"]]
        self.assertGreater(len(climas) / len(jogos), 0.999)
        self.assertTrue(all(-5 < c["temperatura"] < 45 and 0 <= c["chuva"] < 100 and 0 <= c["umidade"] <= 100 and 0 <= c["vento"] < 100 for c in climas))

    def test_mesmo_nome_aponta_para_o_estadio_da_epoca(self):
        def fonte_nova(ano):
            return {j["estadio"] for j in dados.temporada(ano)["jogos"] if "Fonte Nova" in j["arena"]}
        self.assertEqual(fonte_nova(2003), {"Q1191717"})
        self.assertEqual(fonte_nova(2024), {"Q6499360"})

    def test_estadio_do_jogo_existe_e_fica_no_brasil(self):
        estadios = {e["id"]: e for e in dados.estadios()}
        jogos = [j for a in dados.temporadas() for j in dados.temporada(a)["jogos"]]
        com = [j for j in jogos if j["estadio"]]
        self.assertGreater(len(com) / len(jogos), 0.99)
        self.assertTrue(all(j["arena"] in estadios[j["estadio"]]["nomes"] for j in com))
        self.assertTrue(all(-34 < e["latitude"] < 6 and -74 < e["longitude"] < -34 for e in estadios.values() if e["latitude"]))
        self.assertEqual(pegar("/estadios?nome=vila belmiro")["itens"][0]["cidade"], "Santos")
        self.assertTrue(all(e["uf"] == "PE" for e in pegar("/estadios?uf=pe")["itens"]))

    def test_confrontos(self):
        c = pegar("/confrontos?clube=palmeiras&adversario=corinthians")
        self.assertEqual((c["jogos"], c["vitorias"] + c["empates"] + c["derrotas"]), (len(c["partidas"]), c["jogos"]))
        inverso = pegar("/confrontos?clube=corinthians&adversario=palmeiras")
        self.assertEqual((c["vitorias"], c["golsPro"]), (inverso["derrotas"], inverso["golsContra"]))
        casa, fora = (pegar(f"/confrontos?clube=palmeiras&adversario=corinthians&mando={m}")["jogos"] for m in ("casa", "fora"))
        self.assertEqual(casa + fora, c["jogos"])
        self.assertEqual(pegar("/confrontos?clube=remo&adversario=nautico")["jogos"], 0)
        self.assertEqual(cliente.get("/v1/confrontos?clube=remo&adversario=remo").status_code, 422)

    def test_tabela_por_mando_soma_a_geral(self):
        geral, casa, fora = ({l["clube"]: l["pontos"] for l in pegar(f"/temporadas/2025/rodadas/38{q}")} for q in ("", "?mando=casa", "?mando=fora"))
        self.assertEqual(geral, {c: casa[c] + fora[c] for c in geral})

    def test_publico_tecnicos_e_artilheiros_antigos(self):
        for ano in dados.temporadas():
            p = pegar(f"/temporadas/{ano}/publico")
            self.assertEqual(p["media"], round(p["total"] / p["jogos"]) if p["total"] and p["jogos"] else None, ano)
        self.assertEqual(pegar("/temporadas/2003/artilheiros?primeiros=1"), [{"atleta": "Dimba", "clube": "Goiás", "gols": 31, "penaltis": None}])
        self.assertTrue(all(t["clube"] == "Bahia" for t in pegar("/temporadas/2003/tecnicos?clube=bahia")))
        self.assertEqual(pegar("/clubes/santos")["cidade"], "Santos")

    def test_cors_etag_fraco_e_compressao(self):
        r = cliente.get("/v1/clubes", headers={"Accept-Encoding": "gzip"})
        self.assertEqual((r.headers["access-control-allow-origin"], r.headers["content-encoding"]), ("*", "gzip"))
        for valor in (r.headers["etag"], r.headers["etag"].removeprefix("W/"), f'"outro", {r.headers["etag"]}'):
            self.assertEqual(cliente.get("/v1/clubes", headers={"If-None-Match": valor}).status_code, 304)


if __name__ == "__main__":
    unittest.main()
