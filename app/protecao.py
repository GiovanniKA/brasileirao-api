"""Middleware: identificador de pedido, log, cabeçalhos de segurança, ETag e limite de requisições."""

import hashlib
import logging
import os
import time
import uuid

from fastapi import Request
from fastapi.responses import JSONResponse, Response

log = logging.getLogger("api")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

LIMITE = int(os.environ.get("BRASILEIRAO_LIMITE_POR_MINUTO", "120"))  # 0 desliga
_janelas: dict[str, tuple[int, int]] = {}  # ip -> (minuto, pedidos); shortcut: um processo só, Redis se houver réplicas


def _estourou(ip: str) -> bool:
    minuto = int(time.time() // 60)
    if len(_janelas) > 10_000:  # evita crescer sem limite
        _janelas.clear()
    m, n = _janelas.get(ip, (minuto, 0))
    n = n + 1 if m == minuto else 1
    _janelas[ip] = (minuto, n)
    return n > LIMITE


async def protecao(request: Request, call_next):
    inicio = time.perf_counter()
    id_ = request.headers.get("x-request-id", "")[:64] or uuid.uuid4().hex[:12]
    ip = request.client.host if request.client else "?"
    if LIMITE and request.url.path != "/saude" and _estourou(ip):
        resposta = JSONResponse({"detalhe": "Muitas requisições. Tente de novo em instantes."}, 429, {"Retry-After": "60"})
    else:
        resposta = await call_next(request)
        if request.method == "GET" and resposta.status_code == 200 and request.url.path != "/saude":
            corpo = b"".join([c async for c in resposta.body_iterator])
            etag = 'W/"' + hashlib.sha256(corpo).hexdigest()[:20] + '"'  # fraco: vale para o corpo comprimido e o normal
            cabecalhos = {k: v for k, v in resposta.headers.items() if k.lower() != "content-length"}
            cabecalhos.update({"ETag": etag, "Cache-Control": "private, no-store" if "/privado/" in request.url.path else "public, max-age=3600"})
            if etag[2:] in {t.strip().removeprefix("W/") for t in request.headers.get("if-none-match", "").split(",")}:
                resposta = Response(status_code=304, headers={"ETag": etag, "Cache-Control": cabecalhos["Cache-Control"]})
            else:
                resposta = Response(corpo, 200, cabecalhos, resposta.media_type)
    if "/privado/" not in request.url.path:  # dado público pode ser lido por qualquer página; o privado, nunca
        resposta.headers["Access-Control-Allow-Origin"] = "*"
    resposta.headers["X-Request-Id"] = id_
    resposta.headers["X-Content-Type-Options"] = "nosniff"
    resposta.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path not in ("/docs", "/redoc"):  # a página de docs carrega scripts do CDN
        resposta.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    log.info("%s %s %s %s %.1fms", id_, request.method, request.url.path, resposta.status_code, (time.perf_counter() - inicio) * 1000)
    return resposta
