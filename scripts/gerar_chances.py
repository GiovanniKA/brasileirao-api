"""Chances rodada a rodada e avaliação do modelo de 2006 em diante, a partir dos próprios arquivos de dados/.

Uso: python scripts/gerar_chances.py [ano ...]   (precisa de numpy; alguns minutos para todos os anos)

Para cada temporada e rodada, simula 10 mil vezes os jogos que faltam: a diferença de Elo vira média de gols (Poisson),
o Elo muda a cada jogo simulado e a tabela segue o desempate oficial. A ligação entre Elo e gols é ajustada só com as
temporadas anteriores, por isso 2003 a 2005 ficam de fora: servem de histórico inicial. K, mando e a penalidade de quem já caiu
vêm do projeto de estatística, que os escolheu olhando todos os anos. A força no corte é o Elo de antes do próximo jogo da
Série A: se houve copa nesse intervalo, ela já conta. São as duas únicas informações do futuro que entram.
A avaliação de 2026 não é refeita, porque a que existe compara também com as odds do mercado.
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

DADOS = Path(__file__).resolve().parent.parent / "dados"
N, K, MANDO, PENALIDADE = 10_000, 10.9, 97, 160
TIPOS = {"titulo": lambda p, n: p == 1, "g4": lambda p, n: p <= 4, "g6": lambda p, n: p <= 6, "rebaixamento": lambda p, n: p > n - 4}
DESCRICAO = ("Chance em %, simulada depois de cada rodada (índice 0 é antes da 1ª). g4 e g6 são terminar entre os 4 ou 6 primeiros. "
             "Vale o resultado de campo, sem pontos dados ou tirados pelo STJD.")


def ler(ano: int) -> dict:
    return json.loads((DADOS / f"temporada_{ano}.json").read_text(encoding="utf-8"))


def poisson(x, y):
    """Regressão de Poisson y ~ exp(a + b x), por Newton."""
    X, w = np.column_stack([np.ones_like(x), x]), np.zeros(2)
    for _ in range(25):
        m = np.exp(X @ w)
        w += np.linalg.solve(X.T @ (X * m[:, None]), X.T @ (y - m))
    return w


def matriz(lm, lv, theta):
    """P(placar i x j) de cada jogo, com os empates inflados em (1 + theta)."""
    k = np.arange(11)
    fat = np.cumprod(np.r_[1, k[1:]])
    P = (np.exp(-lm[:, None]) * lm[:, None] ** k / fat)[:, :, None] * (np.exp(-lv[:, None]) * lv[:, None] ** k / fat)[:, None, :]
    P[:, k, k] *= 1 + theta
    return P / P.sum((1, 2), keepdims=True)


def ajustar(anos):
    js = [j for a in anos for j in ler(a)["jogos"] if j["eloMandante"] and j["eloVisitante"]]
    x = np.array([(j["eloMandante"] + MANDO - j["eloVisitante"]) / 400 for j in js])
    gm, gv = np.array([j["golsMandante"] for j in js]), np.array([j["golsVisitante"] for j in js])
    m, v = poisson(x, gm), poisson(x, gv)
    lm, lv = np.exp(m[0] + m[1] * x), np.exp(v[0] + v[1] * x)
    ix = np.arange(len(js)), gm.clip(max=10), gv.clip(max=10)
    theta = max(np.arange(0, 0.31, 0.01), key=lambda t: np.log(matriz(lm, lv, t)[ix]).sum())
    return m, v, theta, np.array([(gm > gv).mean(), (gm == gv).mean(), (gm < gv).mean()])


def sortear(rng, lm, lv, theta):
    """Placar das N simulações. Aceitar todo empate e só 1/(1+theta) do resto infla os empates na medida certa."""
    gm, gv = rng.poisson(lm), rng.poisson(lv)
    refazer = np.flatnonzero((gm != gv) & (rng.random(N) > 1 / (1 + theta)))
    while len(refazer):
        gm[refazer], gv[refazer] = rng.poisson(lm[refazer]), rng.poisson(lv[refazer])
        refazer = refazer[(gm[refazer] != gv[refazer]) & (rng.random(len(refazer)) > 1 / (1 + theta))]
    return gm, gv


def simular(feitos, resto, elo, clubes, camada, rng):
    n, ix = len(clubes), {c: i for i, c in enumerate(clubes)}
    pts, vit, sal, gp = (np.zeros((N, n)) for _ in range(4))
    R = np.tile([elo[c] for c in clubes], (N, 1)).astype(float)
    resta = np.zeros(n)
    m, v, theta, _ = camada

    def somar(a, b, gm, gv):
        pts[:, a] += np.where(gm > gv, 3, gm == gv); pts[:, b] += np.where(gv > gm, 3, gm == gv)
        vit[:, a] += gm > gv; vit[:, b] += gv > gm
        sal[:, a] += gm - gv; sal[:, b] += gv - gm
        gp[:, a] += gm; gp[:, b] += gv

    for j in feitos:
        somar(ix[j["mandante"]], ix[j["visitante"]], np.full(N, j["golsMandante"]), np.full(N, j["golsVisitante"]))
    for j in resto:
        resta[ix[j["mandante"]]] += 1; resta[ix[j["visitante"]]] += 1

    def caiu(c):
        return (pts > (pts[:, c] + 3 * resta[c])[:, None]).sum(1) >= n - 4 + 1

    for j in resto:
        a, b = ix[j["mandante"]], ix[j["visitante"]]
        dif = R[:, a] + MANDO - R[:, b]
        x = (dif - PENALIDADE * caiu(a) + PENALIDADE * caiu(b)) / 400
        gm, gv = sortear(rng, np.exp(m[0] + m[1] * x), np.exp(v[0] + v[1] * x), theta)
        somar(a, b, gm, gv)
        g = np.abs(gm - gv)
        d = K * np.where(g <= 1, 1, np.where(g == 2, 1.5, (11 + g) / 8)) * ((gm > gv) + 0.5 * (gm == gv) - 1 / (1 + 10 ** (-dif / 400)))
        R[:, a] += d; R[:, b] -= d
        resta[a] -= 1; resta[b] -= 1
    pos = (-(pts * 1e9 + vit * 1e6 + (sal + 500) * 1e3 + gp)).argsort(1).argsort(1) + 1
    return {t: 100 * f(pos, n).mean(0) for t, f in TIPOS.items()}


def avaliar(jogos, camada):
    m, v, theta, base = camada
    js = [j for j in jogos if j["eloMandante"] and j["eloVisitante"]]
    x = np.array([(j["eloMandante"] + MANDO - j["eloVisitante"]) / 400 for j in js])
    P = matriz(np.exp(m[0] + m[1] * x), np.exp(v[0] + v[1] * x), theta)
    casa = np.tril(P, -1).sum((1, 2))
    empate = np.trace(P, axis1=1, axis2=2)
    real = np.array([0 if j["golsMandante"] > j["golsVisitante"] else 1 if j["golsMandante"] == j["golsVisitante"] else 2 for j in js])
    linhas = []
    for versao, p in (("Modelo", np.column_stack([casa, empate, 1 - casa - empate])), ("Ingênuo", np.tile(base, (len(js), 1)))):
        linhas.append({"versao": versao, "recorte": "todos os jogos", "jogos": len(js), "perdaLog": round(float(-np.log(p[np.arange(len(js)), real]).mean()), 3),
                       "brier": round(float(((p - np.eye(3)[real]) ** 2).sum(1).mean()), 3), "acertoFavorito": round(float((p.argmax(1) == real).mean()), 3)})
    return linhas


def temporada(ano: int):
    t = ler(ano)
    jogos = sorted(t["jogos"], key=lambda j: (j["data"], j["hora"] or ""))
    clubes = [l["clube"] for l in t["tabelaFinal"]]
    camada = ajustar(range(2003, ano))
    rng = np.random.default_rng(ano)
    por_rodada = []
    for r in range(t["rodadas"] + 1):
        dias = np.sort(np.array([j["data"] for j in jogos if j["rodada"] == max(r, 1)], "datetime64[D]"))
        a, b = dias[(len(dias) - 1) // 2], dias[len(dias) // 2]
        corte = str(a + (b - a) // 2 + np.timedelta64(2 if r else -1, "D"))  # jogo adiado só conta quando foi jogado de verdade
        feitos = [j for j in jogos if j["data"] < corte] if r < t["rodadas"] else jogos
        resto = jogos[len(feitos):]
        elo = {}
        for j in reversed(jogos):  # Elo de antes do próximo jogo; sem próximo jogo, o último conhecido
            for lado in ("Mandante", "Visitante"):
                if (j["data"] >= corte or j[lado.lower()] not in elo) and j[f"elo{lado}"]:
                    elo[j[lado.lower()]] = j[f"elo{lado}"]
        por_rodada.append(simular(feitos, resto, elo, clubes, camada, rng))
    series = [{"clube": c, "tipo": tipo, "porRodada": [round(float(s[tipo][i]), 1) for s in por_rodada]} for tipo in TIPOS for i, c in enumerate(clubes)]
    return ano, series, avaliar(jogos, camada)


def gravar(ano, series, avaliacao=None):
    t = ler(ano)
    t["chances"] = {"descricao": DESCRICAO, "series": series}
    if avaliacao:
        t["avaliacaoModelo"] = avaliacao
    (DADOS / f"temporada_{ano}.json").write_text(json.dumps(t, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    with Pool(4) as p:
        for ano, series, avaliacao in p.imap(temporada, [int(a) for a in sys.argv[1:]] or range(2006, 2027)):
            gravar(ano, series, None if ano == 2026 else avaliacao)
            print(ano, *((l["versao"], l["perdaLog"], l["acertoFavorito"]) for l in avaliacao), flush=True)
