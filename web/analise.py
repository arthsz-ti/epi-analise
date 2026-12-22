"""Liga a parte web ao pacote visao e guarda por um tempo o que o modelo viu."""

import json
import secrets
import threading
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from django.core.cache import cache
from PIL import Image, ImageOps

from visao import modelo
from visao.conferencia import conferir
from visao.itens import Objetos, agrupar_palpites

DADOS = Path(__file__).parent / "dados"
LADO_MAXIMO = 1600
PIXELS_MAXIMOS = 50_000_000
FILA_MAXIMA = 4

_fila = threading.Semaphore(FILA_MAXIMA)


class FotoInvalida(Exception):
    pass


class Ocupado(Exception):
    pass


@dataclass
class Analise:
    largura: int
    altura: int
    objetos: Objetos

    def conferir(self, clique=None, esperado=None):
        resultado = conferir(self.objetos, self.largura, self.altura, clique, esperado)
        if resultado is None:
            return None
        return {**asdict(resultado), "encontrados": resultado.encontrados, "situacao": resultado.situacao}


def abrir_foto(arquivo):
    try:
        imagem = Image.open(arquivo, formats=["JPEG", "PNG", "WEBP"])
        if imagem.width * imagem.height > PIXELS_MAXIMOS:
            raise FotoInvalida("A foto tem pixels demais. Envie uma versão menor.")
        imagem = ImageOps.exif_transpose(imagem).convert("RGB")
    except FotoInvalida:
        raise
    except Exception as erro:
        raise FotoInvalida("Não consegui abrir esse arquivo. Envie uma foto JPG, PNG ou WebP.") from erro
    if min(imagem.size) < 32:
        raise FotoInvalida("A foto é pequena demais para analisar.")
    imagem.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
    return imagem


def analisar(imagem):
    if not _fila.acquire(blocking=False):
        raise Ocupado
    try:
        caixas, vetores = modelo.olhar(imagem)
    finally:
        _fila.release()
    return Analise(*imagem.size, agrupar_palpites(caixas, vetores, *imagem.size))


def guardar(analise):
    codigo = secrets.token_urlsafe(16)
    cache.set(codigo, analise)
    return codigo


def buscar(codigo):
    if codigo in exemplos():
        return _analise_do_exemplo(codigo)
    return cache.get(codigo)


@lru_cache
def exemplos():
    lista = json.loads((DADOS / "exemplos.json").read_text(encoding="utf-8"))
    return {exemplo["codigo"]: exemplo for exemplo in lista}


@lru_cache
def _analise_do_exemplo(codigo):
    with np.load(DADOS / f"{codigo}.npz") as z:
        return Analise(int(z["tamanho"][0]), int(z["tamanho"][1]), Objetos(z["caixas"], z["vetores"].astype("f4"), z["apoio"]))


def salvar_exemplo(codigo, analise):
    o = analise.objetos
    np.savez_compressed(
        DADOS / f"{codigo}.npz",
        tamanho=[analise.largura, analise.altura],
        caixas=o.caixas,
        vetores=o.vetores.astype("f2"),
        apoio=o.apoio,
    )
