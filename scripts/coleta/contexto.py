#!/usr/bin/env python3
"""Coleta contexto aberto do Brasileirão: clubes e estádios (Wikidata, CC0) e clima (Open-Meteo, CC BY 4.0).

Uso, numa pasta fora do repositório: python /caminho/do/repositorio/scripts/coleta/contexto.py /caminho/do/repositorio [--sem-clima]
Grava clubes.json, estadios.json, sem_identificacao.json e clima.json na pasta atual. As respostas ficam em cache/
(rodar de novo continua de onde parou). Em 429 ou 403, para.
"""
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path.cwd()
CACHE = AQUI / "cache"
AGENTE = "brasileirao-api/1.0"
BRASILIA = ZoneInfo("America/Sao_Paulo")  # inclui o horário de verão antigo

SPARQL_ESTADIOS = """SELECT ?s ?pt ?en (GROUP_CONCAT(DISTINCT ?alt;separator="|") AS ?alts) (SAMPLE(?c) AS ?coord) (MAX(?cap) AS ?capacidade) (GROUP_CONCAT(DISTINCT ?op;separator="|") AS ?abertura) (GROUP_CONCAT(DISTINCT ?inc;separator="|") AS ?inception) (SAMPLE(?cl) AS ?cidade) (GROUP_CONCAT(DISTINCT ?ufc;separator="|") AS ?uf) WHERE { ?s wdt:P31/wdt:P279* wd:Q483110; wdt:P17 wd:Q155. OPTIONAL{?s rdfs:label ?pt FILTER(lang(?pt)="pt")} OPTIONAL{?s rdfs:label ?en FILTER(lang(?en)="en")} OPTIONAL{?s skos:altLabel ?alt FILTER(lang(?alt) IN ("pt","pt-br","en"))} OPTIONAL{?s wdt:P625 ?c} OPTIONAL{?s wdt:P1083 ?cap} OPTIONAL{?s wdt:P1619 ?op} OPTIONAL{?s wdt:P571 ?inc} OPTIONAL{?s wdt:P131 ?m. ?m rdfs:label ?cl FILTER(lang(?cl)="pt")} OPTIONAL{?s wdt:P131* ?e. ?e wdt:P300 ?ufc FILTER(STRSTARTS(?ufc,"BR-"))}} GROUP BY ?s ?pt ?en"""
SPARQL_CLUBES = """SELECT ?s ?pt (GROUP_CONCAT(DISTINCT ?alt;separator="|") AS ?alts) (GROUP_CONCAT(DISTINCT ?of;separator="|") AS ?oficial) (GROUP_CONCAT(DISTINCT ?inc;separator="|") AS ?inception) (GROUP_CONCAT(DISTINCT ?cl;separator="|") AS ?cidade) (GROUP_CONCAT(DISTINCT ?ufc;separator="|") AS ?uf) WHERE { ?s wdt:P31/wdt:P279* wd:Q476028; wdt:P17 wd:Q155. ?s rdfs:label ?pt FILTER(lang(?pt)="pt") OPTIONAL{?s skos:altLabel ?alt FILTER(lang(?alt)="pt")} OPTIONAL{?s wdt:P1448 ?of} OPTIONAL{?s p:P571/psv:P571 [wikibase:timeValue ?t; wikibase:timePrecision ?pr] BIND(CONCAT(STR(?t),"@",STR(?pr)) AS ?inc)} OPTIONAL{?s wdt:P159 ?m. ?m rdfs:label ?cl FILTER(lang(?cl)="pt") OPTIONAL{?m wdt:P131* ?e. ?e wdt:P300 ?ufc FILTER(STRSTARTS(?ufc,"BR-"))}}} GROUP BY ?s ?pt"""

# clube do repositório | QID | cidade | UF
CLUBES = """América-MG|?|Belo Horizonte|MG
América-RN|Q482262|Natal|RN
Athletico-PR|Q506832|Curitiba|PR
Atlético-GO|Q198034|Goiânia|GO
Atlético-MG|Q270995|Belo Horizonte|MG
Avaí|Q374069|Florianópolis|SC
Bahia|Q198032|Salvador|BA
Barueri|Q133520|Barueri|SP
Botafogo|Q80958|Rio de Janeiro|RJ
Bragantino|Q541744|Bragança Paulista|SP
Brasiliense|Q522566|Taguatinga|DF
CSA|Q928885|Maceió|AL
Ceará|Q1052219|Fortaleza|CE
Chapecoense|Q2536715|Chapecó|SC
Corinthians|Q35933|São Paulo|SP
Coritiba|Q478317|Curitiba|PR
Criciúma|Q598834|Criciúma|SC
Cruzeiro|Q188277|Belo Horizonte|MG
Cuiabá|Q2945011|Cuiabá|MT
Figueirense|Q218334|Florianópolis|SC
Flamengo|Q17479|Rio de Janeiro|RJ
Fluminense|Q80987|Rio de Janeiro|RJ
Fortaleza|Q188841|Fortaleza|CE
Goiás|Q816779|Goiânia|GO
Grêmio|Q221695|Porto Alegre|RS
Grêmio Prudente|Q133520|Presidente Prudente|SP
Guarani|Q1133475|Campinas|SP
Internacional|Q80845|Porto Alegre|RS
Ipatinga|Q98921|Ipatinga|MG
Joinville|Q2035444|Joinville|SC
Juventude|Q910453|Caxias do Sul|RS
Mirassol|Q2622870|Mirassol|SP
Náutico|Q73971|Recife|PE
Palmeiras|Q80964|São Paulo|SP
Paraná|Q838534|Curitiba|PR
Paysandu|Q1508285|Belém|PA
Ponte Preta|Q219120|Campinas|SP
Portuguesa|Q204675|São Paulo|SP
Remo|Q2552872|Belém|PA
Santa Cruz|Q508440|Recife|PE
Santo André|Q1274296|Santo André|SP
Santos|Q80955|Santos|SP
Sport|Q219098|Recife|PE
São Caetano|Q290940|São Caetano do Sul|SP
São Paulo|Q38568|São Paulo|SP
Vasco|Q5014111|Rio de Janeiro|RJ
Vitória|Q274465|Salvador|BA"""

# QID | cidade | UF | grafias exatas no repositório (separadas por ";")
# "nome@2003-2012" limita a grafia a essas temporadas (mesmo nome, estádios diferentes).
ESTADIOS = """Q741755|Santos|SP|Vila Belmiro;Estádio Urbano Caldeira
Q4788902|São Paulo|SP|Allianz Parque
Q1370747|São Paulo|SP|Palestra Itália;Parque Antártica;Parque Antártica*(PF)
Q1370676|Recife|PE|Adelmar da Costa Carvalho;Ilha do Retiro
Q640421|Recife|PE|Aflitos
Q3311998|Caxias do Sul|RS|Alfredo Jaconi
Q5401961|São Caetano do Sul|SP|Anacleto Campanella;A Campanella*(PF);A.Campanella*(PF)
Q14552165|Brasília|DF|Mané Garrincha@2003-2010
Q336088|Brasília|DF|Mané Garrincha@2011-2026;Arena BRB Mané Garrincha;Estádio Nacional de Brasília
Q2860815|Barueri|SP|Arena Barueri
Q958185|Fortaleza|CE|Arena Castelão;Castelão;Castelão (CE);Plácido Castelo
Q1309033|São Luís|MA|Castelão de São Luís
Q14928349|Chapecó|SC|Arena Condá
Q1191717|Salvador|BA|Fonte Nova@2003-2012
Q6499360|Salvador|BA|Fonte Nova@2013-2026;Arena Fonte Nova;Itaipava Arena Fonte Nova
Q4788896|Joinville|SC|Arena Joinville
Q97177489|Belo Horizonte|MG|Arena MRV
Q641448|Cuiabá|MT|Arena Pantanal
Q1362211|São Lourenço da Mata|PE|Arena Pernambuco;Arena de Pernambuco
Q641527|Manaus|AM|Arena da Amazônia
Q606803|Curitiba|PR|Arena da Baixada;Estádio Joaquim Américo Guimarães;Kyocera Arena;Ligga Arena
Q1343986|Natal|RN|Arena das Dunas
Q655753|Porto Alegre|RS|Arena do Grêmio
Q4788929|Sete Lagoas|MG|Arena do Jacaré;Estádio Joaquim Henrique Nogueira-Arena do jacaré
Q741064|Recife|PE|Arruda;Estádio do Arruda
Q176157|Salvador|BA|Barradão
Q4405503|Aracaju|SE|Batistão
Q1050224|Porto Alegre|RS|Beira Rio;Estádio Beira-Rio;Estádio José Pinheiro Borda
Q7695148|São José do Rio Preto|SP|Benedito Teixeira;Teixeirão
Q5401982|Pelotas|RS|Bento Freitas
Q388816|Gama|DF|Bezerrão
Q8144188|Taguatinga|DF|Boca do Jacaré;Serejão
Q2670268|Campinas|SP|Brinco de Ouro;Estádio Brinco de Ouro
Q3030847|Santo André|SP|Bruno J Daniel;Bruno J.Daniel (*PF);Bruno José Daniel
Q3495544|Niterói|RJ|Caio Martins
Q10277233|Mirassol|SP|Campos Maia
Q1343230|São Paulo|SP|Canindé;Estádio Dr. Oswaldo Teixeira Duarte;Estádio do Canindé
Q5402002|Caxias do Sul|RS|Centenário (*PF);Centenário*(PF);Centenário (RS);Estádio Francisco Stédile (Centenário);Estádio Francisco Stédile | Centenário
Q10276846|Macaé|RJ|Cláudio Moacyr;Moacyrzão
Q5402140|Erechim|RS|Colosso da Lagoa
Q1327235|Curitiba|PR|Couto Pereira;Couto Pereira*(PF)
Q9255328|Belém|PA|Curuzu*(PF)
Q1370663|Curitiba|PR|Durival de Brito;Durival de Brito (*PF);Vila Capanema
Q1370694|Presidente Prudente|SP|Prudentão;Eduardo José Farah;Estádio Paulo Constantino
Q5402028|Cariacica|ES|Engenheiro Araripe
Q17489|Rio de Janeiro|RJ|Engenhão;Olímpico Engenhão;Estádio Nilton Santos
Q5402061|Feira de Santana|BA|Estádio Alberto Oliveira;Jóia da Princesa
Q4347293|Goiânia|GO|Estádio Antônio Accioly;Estádio Antônio Accioly - Atlético Goianiense
Q5402040|Araraquara|SP|Estádio Doutor Adhemar de Barros;Fonte Luminosa
Q4841281|Belém|PA|Estádio Evandro Almeida
Q5402039|Mesquita|RJ|Estádio Giulite Coutinho;Giulite Coutinho;G Coutinho*(PF);Édson Passos
Q4347027|Goiânia|GO|Estádio Hailé Pinheiro - Serrinha;Estádio da Serrinha
Q219506|Criciúma|SC|Estádio Heriberto Hülse;Heriberto Hulse
Q909851|Belo Horizonte|MG|Independência;Independência (*PF);Independência*(PF);Estádio Independência;Estádio Raimundo Sampaio
Q1143566|Ipatinga|MG|Ipatingão;Estádio Ipatingão
Q9296890|Itumbiara|GO|Estádio Municipal Juscelino Kubitschek;Juscelino Kubitscheck
Q1370705|Uberlândia|MG|Estádio Municipal Parque do Sabiá;Estádio Parque do Sabiá;Parque do Sabiá
Q1370657|Volta Redonda|RJ|Estádio Municipal General Raulino de Oliveira;Raulino de Oliveira;R de Oliveira*(PF)
Q655175|São Paulo|SP|Pacaembu;Pacaembu*(PF);Estádio Municipal Paulo Machado de Carvalho
Q5402144|Goiânia|GO|Estádio Olímpico Pedro Ludovico Teixeira
Q5402169|Maceió|AL|Estádio Rei Pelé
Q924172|Goiânia|GO|Serra Dourada;Estádio Serra Dourada;Estádio do Governo do Estado de Goiás (Serra Dourada)
Q721419|Rio de Janeiro|RJ|São Januário;Estádio São Januário;Estádio Vasco da Gama
Q5402185|Maringá|PR|Willie Davids;Estádio Willie Davids
Q143064|Londrina|PR|Estádio do Café
Q1272188|Salvador|BA|Pituaçu;Estádio de Pituaçu
Q10277543|Novo Hamburgo|RS|Estádio do Vale
Q5402116|Juiz de Fora|MG|Helenão;Mário Helênio;Municipal Juiz de Fora;Juiz de Fora
Q5402068|Cariacica|ES|Kléber Andrade
Q9255334|Caruaru|PE|Luiz Lacerda
Q3495715|Rio de Janeiro|RJ|Luso Brasileiro;Luso Brasileiro*(PF);Luso-Brasileiro
Q6723359|Natal|RN|Machadão
Q1370732|Belém|PA|Mangueirão
Q155174|Rio de Janeiro|RJ|Maracanã
Q6814167|Varginha|MG|Melão
Q910370|Belo Horizonte|MG|Mineirão
Q10277121|Limeira|SP|Mj José Levi Sobrinho
Q691270|Campinas|SP|Moisés Lucarelli
Q3309154|Campo Grande|MS|Morenão;Pedro Pedrossian
Q821761|São Paulo|SP|MorumBIS;Morumbi
Q5402133|Bragança Paulista|SP|Nabizão
Q1362236|São Paulo|SP|Neo Química Arena
Q3206405|Mogi Mirim|SP|Papa J.Paulo II (*PF);Romildo Ferreira;Romildão;Wilson de Barros;Wilson de Barros*(PF)
Q1370738|Porto Alegre|RS|Olímpico
Q5402146|Cascavel|PR|Olímpico Regional
Q1370730|Florianópolis|SC|Orlando Scarpelli
Q3315344|Curitiba|PR|Pinheirão
Q10277413|Fortaleza|CE|Presidente Vargas;Estádio Presidente Vargas;Pres Vargas*(PF)
Q10277414|São Bernardo do Campo|SP|Primeiro de Maio São Bernardo do Campo
Q1370775|Florianópolis|SC|Ressacada
Q5402167|Ribeirão Preto|SP|Santa Cruz
Q5402177|Curitiba|PR|Vila Olímpica
Q379306|Manaus|AM|Vivaldo Lima"""

# Itens obtidos pela busca do Wikidata (fora da consulta SPARQL): só nome e coordenadas.
EXTRAS = {
    "Q4788896": ("Arena Joinville", -26.316667, -48.833611),
    "Q4347293": ("Estádio Antônio Accioly", -16.670208, -49.284272),
    "Q1343230": ("Estádio Doutor Oswaldo Teixeira Duarte", -23.520556, -46.618333),
}

SEM_ID = {
    "Antônio Guimarães": "Portuguesa x Vasco (2008): o único item com nome parecido fica em Tombos-MG e não há como confirmar que é o local do jogo.",
    "Estádio Municipal Cicero De Souza Marques": "Nenhum item encontrado no Wikidata (parece ser em Bragança Paulista).",
    "Novelli Júnior": "Nenhum item encontrado na consulta ao Wikidata (parece ser em Itu).",
}

# Sem coordenada no Wikidata: o clima usa o centro da cidade, perto o bastante para a grade do modelo (cerca de 10 km ou mais).
CIDADES = {
    "Estádio Municipal Cicero De Souza Marques": (-22.95, -46.54),  # Bragança Paulista-SP
    "Estádio do Vale": (-29.68, -51.13),  # Novo Hamburgo-RS
    "Novelli Júnior": (-23.26, -47.30),  # Itu-SP
}

ALERTAS = {
    "Q14552165": "Antigo Mané Garrincha, demolido; separado do atual pela temporada.",
    "Q3206405": "A ligação de 'Wilson de Barros' com este estádio (nome antigo) não consta nos apelidos do Wikidata.",
    "Q1370694": "'Eduardo José Farah' tratado como nome antigo do Prudentão; não consta no Wikidata consultado.",
    "Q9296890": "Estádio JK de Itumbiara deduzido pelo mandante (Goiás); há outros estádios JK.",
    "Q5402177": "'Vila Olímpica' deduzida pelo mandante (Athletico-PR, 2013).",
    "Q5402167": "'Santa Cruz' é o de Ribeirão Preto (não é o Arruda).",
    "Q821761": "Capacidade anulada: o Wikidata traz o recorde histórico (120000), não a atual.",
}

# Caixas aproximadas por UF: lat_min, lat_max, lon_min, lon_max
CAIXAS = {
    "AL": (-10.6, -8.7, -38.3, -35.1), "AM": (-9.9, 2.3, -73.9, -56.0), "BA": (-18.4, -8.5, -46.7, -37.3),
    "CE": (-7.9, -2.7, -41.5, -37.2), "DF": (-16.1, -15.4, -48.3, -47.3), "ES": (-21.4, -17.8, -41.9, -39.6),
    "GO": (-19.5, -12.3, -53.3, -45.9), "MA": (-10.3, -1.0, -48.8, -41.7), "MG": (-23.0, -14.2, -51.1, -39.8),
    "MS": (-24.1, -17.1, -58.2, -50.9), "MT": (-18.1, -7.3, -61.7, -50.2), "PA": (-9.9, 2.6, -58.9, -46.0),
    "PE": (-9.5, -7.2, -41.4, -34.8), "PR": (-26.8, -22.5, -54.7, -48.0), "RJ": (-23.4, -20.7, -44.9, -40.9),
    "RN": (-7.0, -4.8, -38.6, -34.9), "RS": (-33.8, -27.0, -57.7, -49.7), "SC": (-29.4, -25.9, -53.9, -48.3),
    "SE": (-11.6, -9.5, -38.3, -36.4), "SP": (-25.4, -19.7, -53.2, -44.1),
}


class Bloqueado(Exception):
    pass


def esperar_cota(chamadas, teto=4500):
    """Janela móvel de 1 hora: no máximo `teto` chamadas ao Open-Meteo (limite publicado: 5000)."""
    while True:
        agora = time.time()
        chamadas[:] = [t for t in chamadas if agora - t < 3600]
        if len(chamadas) < teto:
            chamadas.append(agora)
            return
        time.sleep(chamadas[0] + 3600 - agora + 1)


def baixar(url, arquivo, cabecalhos=None, pausa=1.0):
    """GET com cache em disco. Em 429 ou 403 levanta Bloqueado, sem insistir."""
    if arquivo.exists():
        return json.loads(arquivo.read_text())
    pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE, **(cabecalhos or {})})
    try:
        with urllib.request.urlopen(pedido, timeout=60) as r:
            dados = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise Bloqueado(f"HTTP {e.code}: {e.read()[:200]!r}")
        raise
    arquivo.write_text(json.dumps(dados))
    time.sleep(pausa)
    return dados


def wikidata(consulta, nome):
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": consulta})
    d = baixar(url, CACHE / nome, {"Accept": "application/sparql-results+json"}, pausa=3)
    return {b["s"]["value"].rsplit("/", 1)[1]: {k: v["value"] for k, v in b.items()} for b in d["results"]["bindings"]}


def gravar(nome, obj):
    (AQUI / nome).write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n")
    print(nome, len(obj))


def data_wd(texto):
    """Menor data informada; '01-01' é tratado como 'só o ano'."""
    datas = sorted(t[:10] for t in texto.split("|") if t[:2] in ("18", "19", "20"))
    if not datas:
        return None
    return datas[0][:4] if datas[0].endswith("-01-01") else datas[0]


def montar_clubes(temporadas):
    wd = wikidata(SPARQL_CLUBES, "clubes_wd.json")
    no_repo = {t["clube"] for d in temporadas for t in d["tabelaFinal"]}
    saida = []
    for linha in CLUBES.splitlines():
        clube, qid, cidade, uf = linha.split("|")
        if qid == "?":  # acha o América-MG pelo nome e pela UF
            achados = [q for q, b in wd.items() if b["pt"].startswith("América Futebol Clube") and "BR-MG" in b.get("uf", "")
                       and ("Mineiro" in b["pt"] or "Minas" in b["pt"] or "Belo Horizonte" in b.get("cidade", ""))]
            qid = achados[0] if len(achados) == 1 else None
        b = wd.get(qid, {})
        fundacao = None
        if b.get("inception"):
            valor, precisao = sorted(b["inception"].split("|"))[0].split("@")
            fundacao = valor[:10] if precisao == "11" else valor[:4] if int(precisao) >= 9 else None
        saida.append({"clube": clube, "nomeCompleto": (b.get("oficial", "").split("|")[0] or b.get("pt")),
                      "cidade": cidade, "uf": uf, "fundacao": fundacao, "wikidata": qid})
    assert {c["clube"] for c in saida} == no_repo, no_repo ^ {c["clube"] for c in saida}
    gravar("clubes.json", saida)
    return saida


def montar_estadios(temporadas):
    wd = wikidata(SPARQL_ESTADIOS, "estadios_wd.json")
    saida, indice = [], {}  # indice[grafia] = [(ano_ini, ano_fim, estadio)]
    for linha in ESTADIOS.splitlines():
        qid, cidade, uf, resto = linha.split("|", 3)
        # "|" também aparece dentro de uma grafia, por isso o split limitado
        b = wd.get(qid)
        if b:
            nome = b.get("pt") or b.get("en")
            lat = lon = None
            if b.get("coord"):
                lon, lat = (round(float(x), 6) for x in b["coord"][6:-1].split())
            cap = int(float(b["capacidade"])) if b.get("capacidade") else None
            inaug = data_wd(b.get("abertura", "")) or data_wd(b.get("inception", ""))
            if b.get("uf"):
                assert f"BR-{uf}" in b["uf"].split("|"), (qid, uf, b["uf"])
        else:
            (nome, lat, lon), cap, inaug = EXTRAS[qid], None, None
        if qid == "Q821761":
            cap = None
        e = {"id": qid, "nome": nome, "nomes": [], "cidade": cidade, "uf": uf, "latitude": lat,
             "longitude": lon, "capacidade": cap, "inauguracao": inaug}
        for grafia in resto.split(";"):
            grafia, _, anos = grafia.partition("@")
            ini, fim = (int(x) for x in anos.split("-")) if anos else (0, 9999)
            e["nomes"].append(grafia)
            if anos:
                e.setdefault("temporadas", {})[grafia] = [ini, fim]
            indice.setdefault(grafia, []).append((ini, fim, e))
        if qid in ALERTAS:
            e["observacao"] = ALERTAS[qid]
        if lat is not None:
            a, b_, c, d = CAIXAS[uf]
            assert a <= lat <= b_ and c <= lon <= d, ("coordenada fora da UF", qid, nome, lat, lon, uf)
        saida.append(e)
    no_repo = {j["arena"] for d in temporadas for j in d["jogos"]}
    assert no_repo == set(indice) | set(SEM_ID), no_repo ^ (set(indice) | set(SEM_ID))
    assert len({e["id"] for e in saida}) == len(saida)
    gravar("estadios.json", saida)
    jogos = [(d["temporada"], j) for d in temporadas for j in d["jogos"]]
    gravar("sem_identificacao.json", [
        {"nome": n, "motivo": m, "jogos": [j["id"] for _, j in jogos if j["arena"] == n]} for n, m in SEM_ID.items()])

    def estadio(ano, arena):
        return next((e for ini, fim, e in indice.get(arena, []) if ini <= ano <= fim), None)

    return saida, estadio


def conferir_mandantes(temporadas, clubes, estadio):
    """Lista estádios em que nenhum mandante é da mesma UF (campo neutro ou erro de mapeamento)."""
    uf_clube = {c["clube"]: c["uf"] for c in clubes}
    mandantes = {}
    for d in temporadas:
        for j in d["jogos"]:
            e = estadio(d["temporada"], j["arena"])
            if e:
                mandantes.setdefault((e["nome"], e["uf"]), set()).add(j["mandante"])
    for (nome, uf), ms in sorted(mandantes.items()):
        if not any(uf_clube[m] == uf for m in ms):
            print("  sem mandante local:", nome, uf, sorted(ms))


def instante_utc(j):
    """Hora cheia do início, em UTC. 5 min de folga para que 15:59 conte como 16h."""
    local = dt.datetime.fromisoformat(f"{j['data']}T{j['hora']}").replace(tzinfo=BRASILIA)
    u = local.astimezone(dt.timezone.utc) + dt.timedelta(minutes=5)
    return u.replace(minute=0, tzinfo=None)


def coletar_clima(temporadas, estadio):
    pontos = {}  # (lat, lon) -> [(hora_utc, temporada, id)]
    for d in temporadas:
        horas = {j["hora"] for j in d["jogos"]}
        if len(horas) == 1:
            print("temporada com hora fictícia, sem clima:", d["temporada"])
            continue
        for j in d["jogos"]:
            e = estadio(d["temporada"], j["arena"])
            ponto = (round(e["latitude"], 2), round(e["longitude"], 2)) if e and e["latitude"] is not None else CIDADES.get(j["arena"])
            if ponto and j["hora"] != "00:00":
                pontos.setdefault(ponto, []).append(
                    (instante_utc(j), d["temporada"], j["id"]))
    # Lotes de até 14 dias por local: contam como 1 chamada no limite gratuito.
    lotes = []
    for ponto, jogos in sorted(pontos.items()):
        jogos.sort()
        lote = []
        for jogo in jogos:
            fim = (jogo[0] + dt.timedelta(hours=1)).date()
            if lote and (fim - lote[0][0].date()).days > 13:
                lotes.append((ponto, lote))
                lote = []
            lote.append(jogo)
        lotes.append((ponto, lote))
    print("lotes de clima:", len(lotes), flush=True)
    (CACHE / "clima").mkdir(exist_ok=True)
    saida, parada = [], None
    # chamadas da última hora (inclusive de execuções anteriores, pela data dos arquivos em cache)
    chamadas = sorted(a.stat().st_mtime for a in (CACHE / "clima").glob("*.json"))
    for n, ((lat, lon), lote) in enumerate(lotes):
        ini, fim = lote[0][0].date(), (lote[-1][0] + dt.timedelta(hours=1)).date()
        arq = CACHE / "clima" / f"{lat}_{lon}_{ini}_{fim}.json"
        if parada and not arq.exists():
            continue
        url = "https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode({
            "latitude": lat, "longitude": lon, "start_date": ini, "end_date": fim,
            "hourly": "temperature_2m,precipitation,relative_humidity_2m,wind_speed_10m",
            "timezone": "GMT", "wind_speed_unit": "kmh"})
        if not arq.exists():
            esperar_cota(chamadas)
        h = None
        for tentativa in range(4):  # só falha de rede é repetida; 429 e 403 param na hora
            try:
                h = baixar(url, arq, pausa=0.5)["hourly"]  # no máximo 120 por minuto (limite: 600)
                break
            except Bloqueado as erro:
                parada = str(erro)
                break
            except (urllib.error.URLError, TimeoutError, ConnectionError) as erro:
                if tentativa == 3:
                    parada = str(erro)
                else:
                    time.sleep(30)
                    esperar_cota(chamadas)
        if h is None:
            print("PAROU no lote", n, parada, flush=True)
            continue
        pos = {t: i for i, t in enumerate(h["time"])}
        for quando, temporada, jid in lote:
            i = pos[quando.strftime("%Y-%m-%dT%H:%M")]
            # precipitation é o acumulado da hora anterior: a hora do jogo está em i+1
            r = {"jogo": jid, "temporada": temporada, "temperatura": h["temperature_2m"][i],
                 "chuva": h["precipitation"][pos[(quando + dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")]],
                 "umidade": h["relative_humidity_2m"][i], "vento": h["wind_speed_10m"][i]}
            if any(r[k] is not None for k in ("temperatura", "chuva", "umidade", "vento")):
                saida.append(r)
        if n % 250 == 0:
            print("lote", n, flush=True)
    saida.sort(key=lambda r: (r["temporada"], r["jogo"]))
    gravar("clima.json", saida)
    print("cobertura (jogos com clima / total):")
    for d in temporadas:
        com = sum(r["temporada"] == d["temporada"] for r in saida)
        print(f"  {d['temporada']}: {com}/{len(d['jogos'])}")


def main():
    CACHE.mkdir(exist_ok=True)
    repo = Path(sys.argv[1])
    temporadas = [json.loads(p.read_text()) for p in sorted((repo / "dados").glob("temporada_*.json"))]
    clubes = montar_clubes(temporadas)
    _, estadio = montar_estadios(temporadas)
    conferir_mandantes(temporadas, clubes, estadio)
    if "--sem-clima" not in sys.argv:
        coletar_clima(temporadas, estadio)


if __name__ == "__main__":
    main()
