"""Baixa da Wikipédia (CC BY-SA 4.0) as páginas de cada edição da Série A, em português e inglês, para ./bruto/.

Uso, numa pasta vazia fora do repositório: python scripts/coleta/wikipedia_baixar.py
"""
import json
import os
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "brasileirao-api/1.0"}
os.makedirs("bruto", exist_ok=True)


def api(lang, **p):
    p.update(format="json", formatversion=2, maxlag=5)
    u = f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(p)
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))


TIT = {"pt": "Campeonato Brasileiro de Futebol de {} - Série A", "en": "{} Campeonato Brasileiro Série A"}
for lang, t in TIT.items():
    tits = [t.format(y) for y in range(2003, 2027)]
    d = api(lang, action="query", prop="revisions", rvprop="ids|content|timestamp", rvslots="main", redirects=1, titles="|".join(tits))
    pags = {p["title"]: p for p in d["query"]["pages"]}
    red = {r["from"]: r["to"] for r in d["query"].get("redirects", [])}
    cont = d.get("continue")
    while cont:
        time.sleep(1)
        d = api(lang, action="query", prop="revisions", rvprop="ids|content|timestamp", rvslots="main", redirects=1, titles="|".join(tits), **cont)
        for p in d["query"]["pages"]:
            if "revisions" in p: pags[p["title"]] = p
        cont = d.get("continue")
    for y, tt in zip(range(2003, 2027), tits):
        p = pags.get(red.get(tt, tt), {})
        if "revisions" not in p: print("FALTA", lang, y); continue
        r = p["revisions"][0]
        json.dump({"ano": y, "lang": lang, "titulo": p["title"], "revid": r["revid"], "data": r["timestamp"],
                   "texto": r["slots"]["main"]["content"]}, open(f"bruto/{lang}_{y}.json", "w"), ensure_ascii=False)
    time.sleep(1)
