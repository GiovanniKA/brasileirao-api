"""Extrai artilheiros, trocas de técnico, público e vagas do que wikipedia_baixar.py salvou (CC BY-SA 4.0) para ./json/.

Uso, na mesma pasta: python wikipedia_extrair.py PASTA_DADOS_DA_API   (lê só tabelaFinal, gols, técnicos e público, para conferir)
"""
import json, re, sys, unicodedata, urllib.parse
from pathlib import Path

AQUI = Path.cwd()
DADOS = Path(sys.argv[1])
ANOS = range(2003, 2027)
MESES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
MONTHS = "January February March April May June July August September October November December".split()
APELIDOS = {"atletico paranaense": "athletico pr", "athletico paranaense": "athletico pr", "atletico pr": "athletico pr",
            "atletico mineiro": "atletico mg", "atletico goianiense": "atletico go", "vasco da gama": "vasco",
            "internacional rs": "internacional", "guarani sp": "guarani", "sport recife": "sport",
            "america mineiro": "america mg", "red bull bragantino": "bragantino", "prudente": "gremio prudente",
            "gremio prudente futebol": "gremio prudente", "america rn": "america rn"}

def chave(s):
    s = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
    s = " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())
    s = re.sub(r"^(ec|se|cr|sc|aa|fc) | (ec|fc|sc)$", "", s)
    return APELIDOS.get(s, s)

def limpar(s):
    """Wikitexto de uma célula -> texto puro."""
    s = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"<br\s*/?>", " ; ", s)
    s = re.sub(r"<small>|</small>|<span[^>]*>.*?</span>|<sup>.*?</sup>|<[^>]+>", " ", s, flags=re.S)
    s = re.sub(r"\[\[(?:[^\[\]|]*\|)?([^\[\]|]*)\]\]", r"\1", s)
    for _ in range(3):
        s = re.sub(r"\{\{\s*Futebol ([^|{}]+)[^{}]*\}\}", r"\1", s)
        s = re.sub(r"\{\{\s*(?:nowrap|formatnum:)\s*[|:]?([^{}]*)\}\}", r"\1", s, flags=re.I)
        s = re.sub(r"\{\{\s*sortname\s*\|([^|{}]*)\|([^|{}]*)[^{}]*\}\}", r"\1 \2", s, flags=re.I)
        s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    return " ".join(s.replace("'''", "").replace("''", "").replace("&nbsp;", " ").split()).strip(" ;*")

def secoes(t):
    ms = list(re.finditer(r"^(={2,})\s*(.*?)\s*={2,}\s*$", t, re.M))
    for i, m in enumerate(ms):
        yield m[2], t[m.end(): ms[i + 1].start() if i + 1 < len(ms) else len(t)]

def tabela(txt):
    """Primeira wikitable de um trecho -> (cabeçalho, linhas), expandindo rowspan."""
    m = re.search(r"\{\|(.*?)^\s*\|\}", txt, re.S | re.M)
    if not m:
        return [], []
    corpo = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", m[1], flags=re.S)
    cab, linhas, presos = [], [], {}
    for bloco in re.split(r"^\s*\|-.*$", corpo, flags=re.M)[0:]:
        cels, eh_cab = [], True
        partes = re.split(r"^\s*([|!])(?![}+])", bloco, flags=re.M)
        for marca, resto in zip(partes[1::2], partes[2::2]):
            for c in re.split(r"\|\||!!", resto):
                prot = re.sub(r"\{\{.*?\}\}|\[\[.*?\]\]", lambda x: x[0].replace("|", "\0"), c, flags=re.S)
                attr, _, valor = prot.rpartition("|")
                span = re.search(r'rowspan\s*=\s*"?(\d+)', attr)
                cels.append((limpar(valor.replace("\0", "|")), int(span[1]) if span else 1))
                eh_cab &= marca == "!"
        if not cels:
            continue
        if eh_cab and not linhas:
            cab = [v for v, _ in cels]
            continue
        linha, col, fila = [], 0, list(cels)
        while fila or col in presos:
            if col in presos:
                v, n = presos[col]
                presos[col] = (v, n - 1)
                if n == 1:
                    del presos[col]
            else:
                v, n = fila.pop(0)
                if n > 1:
                    presos[col] = (v, n - 1)
            linha.append(v)
            col += 1
        linhas.append(linha)
    return cab, linhas

def coluna(cab, *nomes):
    for i, c in enumerate(cab):
        if any(re.match(n, c, re.I) for n in nomes):
            return i

def pagina(lang, ano):
    d = json.load(open(AQUI / "bruto" / f"{lang}_{ano}.json"))
    url = f"https://{lang}.wikipedia.org/w/index.php?title={urllib.parse.quote(d['titulo'].replace(' ', '_'))}&oldid={d['revid']}"
    return d["texto"], {"url": url, "revisao": d["revid"], "licenca": "CC BY-SA 4.0"}

def clube(nome, temporada, avisos, onde):
    mapa = {chave(t["clube"]): t["clube"] for t in temporada["tabelaFinal"]}
    k = chave(nome)
    if k == "gremio barueri" and k not in mapa:
        k = "barueri"
    if k == "barueri" and k not in mapa:
        k = "gremio barueri"
    if k not in mapa:
        avisos.append(f"{onde}: clube fora da tabelaFinal: {nome!r}")
    return mapa.get(k)

def data_iso(texto, ano):
    m = re.search(r"(\d{1,2})[ºo]?\.?\s*(?:de )?([A-Za-zç]+)(?:\s*(?:de )?(\d{4}))?", texto or "")
    if not m:
        return None
    nome = m[2].lower()
    nomes = MESES if nome in MESES else [x.lower() for x in MONTHS]
    if nome not in nomes:
        return None
    mes = nomes.index(nome) + 1
    a = int(m[3]) if m[3] else ano + (ano == 2020 and mes <= 3)
    return f"{a}-{mes:02d}-{int(m[1]):02d}"

def artilheiros(lang, ano, temp, avisos):
    txt, fonte = pagina(lang, ano)
    for nome, corpo in secoes(txt):
        if not re.search(r"artilh|top (goal ?)?scorer|goalscorer", nome, re.I):
            continue
        cab, linhas = tabela(corpo)
        g, j, c = coluna(cab, "gols", "goals"), coluna(cab, "jogador", "player", "scorer"), coluna(cab, "time", "equipe", "clube", "club", "team")
        if None in (g, j, c):
            continue
        saida = []
        for l in linhas:
            if len(l) <= max(g, j, c):
                continue
            jogs, clubes = l[j].split(" ; "), l[c].split(" ; ")
            gols = re.findall(r"\d+", l[g])
            for i, atleta in enumerate(jogs):
                n = gols[min(i, len(gols) - 1)] if gols else ""
                if n.isdigit() and atleta:
                    cl = clubes[min(i, len(clubes) - 1)]
                    saida.append({"atleta": atleta, "clube": clube(cl, temp, avisos, f"artilheiros {lang} {ano}"), "gols": int(n)})
        if saida:
            return {**fonte, "lista": saida}
    return None

def tecnicos(lang, ano, temp, avisos):
    txt, fonte = pagina(lang, ano)
    for nome, corpo in secoes(txt):
        if not re.search(r"mudanças? de técnicos|(coaching|managerial) changes", nome, re.I):
            continue
        cab, linhas = tabela(corpo)
        c = coluna(cab, "clube", "team")
        sai = coluna(cab, "antecessor", "saiu", "outgoing")
        ent = coluna(cab, "sucessor", "entrou", "incoming", "replaced by", "replacement")
        if None in (c, sai, ent):
            continue
        quando, motivo = coluna(cab, "data", "date of (vacancy|departure)"), coluna(cab, "motivo", "manner")
        rod, pos = coluna(cab, "rod"), coluna(cab, "pos")
        saida = []
        for l in linhas:
            l += [""] * (len(cab) - len(l))
            tec_sai, tec_ent, data = l[sai], l[ent], l[quando] if quando is not None else ""
            if quando is None:  # 2008: a data vem junto do nome, depois do <br>
                tec_sai, _, data = tec_sai.partition(" ; ")
                tec_ent = tec_ent.partition(" ; ")[0]
            if not tec_sai and not tec_ent:
                continue
            num = lambda i: int(m[0]) if i is not None and (m := re.match(r"\d+", l[i])) else None
            saida.append({"clube": clube(l[c], temp, avisos, f"tecnicos {lang} {ano}"), "saiu": tec_sai or None,
                          "dataSaida": data_iso(data, ano), "motivo": (l[motivo] or None) if motivo is not None else None,
                          "rodada": num(rod), "posicao": num(pos), "entrou": tec_ent or None})
        if saida:
            return {**fonte, "trocas": saida}
    return None

def publico(ano, temp, avisos):
    txt, fonte = pagina("pt", ano)
    r = {**fonte, "total": None, "jogos": None, "mediaPorClube": None, "criterio": None}
    for campo, k in (("público", "total"), ("público_jogos", "jogos")):
        m = re.search(rf"^\s*\|\s*{campo}\s*=\s*([\d. ]+)", txt, re.M)
        if m and re.sub(r"\D", "", m[1]):
            r[k] = int(re.sub(r"\D", "", m[1]))
    for nome, corpo in secoes(txt):
        if not re.fullmatch(r"médias? (de público|por clube)", nome, re.I):
            continue
        medias = {}
        corpo = re.sub(r"<!--.*?-->", "", corpo, flags=re.S)
        if re.search(r"^\s*(#|<li>)", corpo, re.M):
            for item in re.findall(r"^\s*(?:#|<li>)(.*)$", corpo, re.M):
                m = re.match(r"(.+?)\s*[–—-]\s*([\d.]+)\b", limpar(item))
                if m:
                    medias[m[1]] = int(m[2].replace(".", ""))
        else:  # 2004 e 2005: duas colunas de clubes lado a lado
            for n, v in re.findall(r"\|\|\s*([^|'\d][^|]*?)\s*\|\|\s*(\d{1,2}[ .]?\d{3})", corpo):
                medias[limpar(n)] = int(re.sub(r"\D", "", v))
        lista = [{"clube": clube(n, temp, avisos, f"publico {ano}"), "media": v} for n, v in medias.items()]
        if lista:
            r["mediaPorClube"] = lista
            r["criterio"] = "mandante, público pagante" if "pagante" in corpo else "mandante"
    return r if r["total"] or r["mediaPorClube"] else None

def vagas(ano, temp, avisos):
    txt, fonte = pagina("en", ano)
    for nome, corpo in secoes(txt):
        if not re.match(r"league table|standings|final standings", nome, re.I) or "ports table" not in corpo:
            continue
        corpo = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", corpo, flags=re.S)
        ordem = re.search(r"\|\s*team_order\s*=\s*([^\n|]+)", corpo)
        codigos = dict(enumerate((x.strip() for x in ordem[1].split(",")), 1)) if ordem else \
            {int(a): b for a, b in re.findall(r"\|\s*team(\d+)\s*=\s*(\w+)", corpo)}
        nomes = {a: limpar(b) for a, b in re.findall(r"\|\s*name_(\w+)\s*=\s*(\[\[.*?\]\]|[^|\n]+)", corpo)}
        res = {int(a): b for a, b in re.findall(r"\|\s*result(\d+)\s*=\s*([\w-]+)", corpo)}
        textos = {a: limpar(b) for a, b in re.findall(r"\|\s*text_([\w-]+)\s*=\s*((?:\[\[.*?\]\]|[^|\n])+)", corpo)}
        notas = {a: limpar(b) for a, b in re.findall(r"\|\s*note_(?:res_)?([\w-]+)\s*=\s*((?:\[\[.*?\]\]|[^|\n])+)", corpo)}
        saida, naApi = [], {t["clube"]: t["posicao"] for t in temp["tabelaFinal"]}
        for p, sigla in sorted(codigos.items()):
            nome_c = clube(nomes.get(sigla, sigla), temp, avisos, f"vagas {ano}")
            cod = res.get(p)
            texto = " ".join(x for x in (textos.get(cod), notas.get(cod)) if x) or None
            if nome_c and naApi[nome_c] != p:
                avisos.append(f"posição {ano}: {nome_c} é {p}º na Wikipédia e {naApi[nome_c]}º na tabelaFinal")
            n = {k: int(v) for k, v in re.findall(rf"\b(win|draw|adjust_points)_{sigla}\s*=\s*([+-]?\d+)", corpo)}
            pontos = 3 * n["win"] + n.get("draw", 0) + n.get("adjust_points", 0) if "win" in n else None
            api = next((x["pontos"] for x in temp["tabelaFinal"] if x["clube"] == nome_c), None)
            if pontos is not None and api is not None and pontos != api:
                avisos.append(f"pontos {ano}: {nome_c} tem {pontos} na Wikipédia en e {api} na tabelaFinal (ajuste {n.get('adjust_points', 0):+d})")
            saida.append({"pontosOficiais": pontos, "clube": nome_c, "posicaoOficial": p, "posicaoNaApi": naApi.get(nome_c), "campeao": p == 1,
                          "libertadores": bool(texto and "Libertadores" in texto),
                          "sulAmericana": bool(texto and re.search("Sudamericana|Sul-Americana", texto)),
                          "rebaixado": bool(texto and re.search("[Rr]elegat", texto)), "textoFonte": texto})
        for k, padrao in (("sulAmericana", "Sudamericana|Sul-Americana"), ("libertadores", "Libertadores")):
            if not any(re.search(padrao, c["textoFonte"] or "") for c in saida):
                for c in saida:
                    c[k] = None
        return {**fonte, "clubes": saida}
    avisos.append(f"vagas {ano}: sem tabela")
    return None

def rebaixados_pt(ano, temp, avisos):
    txt, _ = pagina("pt", ano)
    m = re.search(r"^\s*\|\s*rebaixados\s*=(.*?)(?=^\s*\||^\}\})", txt, re.M | re.S)
    nomes = re.findall(r"\{\{\s*Futebol ([^|{}]+)", m[1]) if m else []
    return {clube(n, temp, avisos, f"rebaixados pt {ano}") for n in nomes}

def salvar(nome, obj):
    (AQUI / "json").mkdir(exist_ok=True)
    json.dump(obj, open(AQUI / "json" / nome, "w"), ensure_ascii=False, indent=1)

temps = {a: json.load(open(DADOS / f"temporada_{a}.json")) for a in ANOS}
avisos, confere = [], []
arts, arts_en, tecs, pubs, vgs = {}, {}, {}, {}, {}
for a, t in temps.items():
    arts[a], arts_en[a] = artilheiros("pt", a, t, avisos), artilheiros("en", a, t, avisos)
    tecs[a] = tecnicos("pt", a, t, avisos) or tecnicos("en", a, t, avisos)
    pubs[a], vgs[a] = publico(a, t, avisos), vagas(a, t, avisos)

    # conferências
    if arts[a] and arts_en[a]:
        topo = lambda x: (max(i["gols"] for i in x["lista"]), {chave(i["atleta"]) for i in x["lista"] if i["gols"] == max(j["gols"] for j in x["lista"])})
        if topo(arts[a]) != topo(arts_en[a]):
            confere.append(f"artilheiro {a}: pt={topo(arts[a])} en={topo(arts_en[a])}")
    if arts[a] and t.get("gols"):
        cont = {}
        for g in t["gols"]:
            if g.get("atleta") and "contra" not in (g.get("tipo") or "").lower():
                k = (g["atleta"], g["clube"])
                cont[k] = cont.get(k, 0) + 1
        (atl, cl), n = max(cont.items(), key=lambda x: x[1])
        top = arts[a]["lista"][0]
        ok = top["gols"] == n and any(i["gols"] == n and i["clube"] == cl for i in arts[a]["lista"])
        confere.append(f"{'ok  ' if ok else 'DIF '}{a} gols[]: {atl} ({cl}) {n} x Wikipédia: {top['atleta']} ({top['clube']}) {top['gols']}")
    if vgs[a]:
        z = {c["clube"] for c in vgs[a]["clubes"] if c["rebaixado"]}
        r = rebaixados_pt(a, t, avisos)
        if z != r:
            confere.append(f"rebaixados {a}: tabela en={sorted(z)} infobox pt={sorted(map(str, r))}")
    if pubs[a] and pubs[a]["mediaPorClube"]:
        casa = {}
        for j in t.get("jogos", []):
            if j.get("publico"):
                casa.setdefault(j["mandante"], []).append(j["publico"])
        difs = [abs(c["media"] / (sum(casa[c["clube"]]) / len(casa[c["clube"]])) - 1) for c in pubs[a]["mediaPorClube"] if c["clube"] in casa]
        if difs:
            confere.append(f"publico {a}: {len(difs)} clubes, diferença mediana {sorted(difs)[len(difs)//2]:.1%}, máxima {max(difs):.1%}")
    p = pubs[a]
    if p and p["mediaPorClube"] and p["total"] and len(p["mediaPorClube"]) >= 20:
        m = sum(c["media"] for c in p["mediaPorClube"]) / len(p["mediaPorClube"])
        confere.append(f"publico {a}: média das médias por clube {m:.0f} x total/jogos {p['total'] / p['jogos']:.0f}")
    soma = [j["publico"] for j in t.get("jogos", []) if j.get("publico")]
    if pubs[a] and pubs[a]["total"] and soma:
        confere.append(f"publico total {a}: jogos={sum(soma)} ({len(soma)}) x Wikipédia={pubs[a]['total']} ({pubs[a]['jogos']}), dif {pubs[a]['total'] / sum(soma) - 1:+.1%}")
    if tecs[a] and any(j.get("tecnicoMandante") for j in t.get("jogos", [])):
        nomes = {chave(j[k]) for j in t["jogos"] for k in ("tecnicoMandante", "tecnicoVisitante") if j.get(k)}
        ent = [x["entrou"] for x in tecs[a]["trocas"] if x["entrou"]]
        achou = sum(any(set(chave(e).split()) & set(n.split()) for n in nomes) for e in ent)
        confere.append(f"tecnicos {a}: {achou}/{len(ent)} sucessores aparecem nos jogos (por parte do nome)")

for nome, dic in (("artilheiros", arts), ("trocas_tecnico", tecs), ("publico", pubs), ("classificacao_vagas", vgs)):
    salvar(f"{nome}.json", [{"temporada": a, **v} for a, v in dic.items() if v])

print("COBERTURA")
for a in ANOS:
    p = pubs[a] or {}
    print(a, "art", len(arts[a]["lista"]) if arts[a] else 0, "tec", len(tecs[a]["trocas"]) if tecs[a] else 0,
          "pubTotal", p.get("total"), "pubClubes", len(p.get("mediaPorClube") or []),
          "vagas", sum(c["textoFonte"] is not None for c in vgs[a]["clubes"]) if vgs[a] else 0)
(AQUI / "conferencia.txt").write_text("\n".join(confere + sorted(set(avisos))) + "\n")
print("\n".join(confere)); print("AVISOS"); print("\n".join(sorted(set(avisos))))
