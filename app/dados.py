"""Leitura dos arquivos `temporada_AAAA.json` da pasta de dados (veja docs/contrato-dados.md)."""

import json
import os
from functools import lru_cache
from pathlib import Path

PASTA = Path(os.environ.get("BRASILEIRAO_DADOS", Path(__file__).resolve().parent.parent / "dados"))


@lru_cache(maxsize=None)
def _ler(arquivo: str, modificado: float) -> dict:
    return json.loads(Path(arquivo).read_text(encoding="utf-8"))


def temporadas() -> list[int]:
    return sorted(int(p.stem.split("_")[1]) for p in PASTA.glob("temporada_*.json"))


def temporada(ano: int) -> dict | None:
    arquivo = PASTA / f"temporada_{ano}.json"
    if not arquivo.exists():
        return None
    return _ler(str(arquivo), arquivo.stat().st_mtime)
