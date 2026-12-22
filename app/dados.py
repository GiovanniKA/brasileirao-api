"""Leitura dos arquivos `temporada_AAAA.json` da pasta de dados (veja docs/contrato-dados.md)."""

import os
from functools import lru_cache
from pathlib import Path

from pydantic import TypeAdapter

from .modelos import Arbitro, ArquivoPrivado, ArquivoTemporada, Jogador

PRIVADA = os.environ.get("BRASILEIRAO_DADOS_PRIVADOS")  # pasta fora do Git, só na máquina de quem coletou
PASTA = Path(os.environ.get("BRASILEIRAO_DADOS", Path(__file__).resolve().parent.parent / "dados"))


@lru_cache(maxsize=None)
def _ler(arquivo: str, modificado: float) -> dict:
    return ArquivoTemporada.model_validate_json(Path(arquivo).read_text(encoding="utf-8")).model_dump()


@lru_cache(maxsize=None)
def _ler_privado(arquivo: str, modificado: float) -> dict:
    return ArquivoPrivado.model_validate_json(Path(arquivo).read_text(encoding="utf-8")).model_dump()


def privado(ano: int) -> dict | None:
    arquivo = Path(PRIVADA or "") / f"privado_{ano}.json"
    return _ler_privado(str(arquivo), arquivo.stat().st_mtime) if PRIVADA and arquivo.exists() else None


def temporadas() -> list[int]:
    return sorted(int(p.stem.split("_")[1]) for p in PASTA.glob("temporada_*.json"))


def temporada(ano: int) -> dict | None:
    arquivo = PASTA / f"temporada_{ano}.json"
    if not arquivo.exists():
        return None
    return _ler(str(arquivo), arquivo.stat().st_mtime)


def _lista(nome: str, modelo) -> list[dict]:
    arquivo = PASTA / nome
    return _ler_lista(str(arquivo), arquivo.stat().st_mtime, modelo) if arquivo.exists() else []


@lru_cache(maxsize=None)
def _ler_lista(arquivo: str, modificado: float, modelo) -> list[dict]:
    return TypeAdapter(list[modelo]).validate_json(Path(arquivo).read_text(encoding="utf-8"))


def arbitros() -> list[dict]:
    return [a.model_dump() for a in _lista("arbitros.json", Arbitro)]


def elencos() -> list[dict]:
    return [j.model_dump() for j in _lista("elencos.json", Jogador)]


def validar_tudo() -> None:
    """Na subida: um arquivo fora do contrato derruba o serviço em vez de dar erro só quando alguém pedir."""
    for ano in temporadas():
        temporada(ano)
    arbitros(), elencos()
