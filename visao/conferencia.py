"""Junta as peças: conta os itens, compara com o esperado e aponta o vazio."""

from dataclasses import dataclass

import numpy as np

from .grade import montar_grade
from .itens import Objetos, aparencia_media, iguais_a, item_do_clique, mais_repetidos, olhar_de_novo

BONUS_GRADE = 1.5


@dataclass
class Resultado:
    itens: list  # caixas x1, y1, x2, y2
    esperado: int
    linhas: int | None
    colunas: int | None
    vazios: list  # caixas estimadas dos lugares vazios

    @property
    def encontrados(self):
        return len(self.itens)

    @property
    def situacao(self):
        if self.encontrados < self.esperado:
            return "falta"
        return "sobra" if self.encontrados > self.esperado else "completa"


def _agrupar(objetos, referencia):
    grupo = iguais_a(objetos, referencia)
    caixas, lados = objetos.caixas[grupo], objetos.lados[grupo]
    # numa caixa cheia, o item da frente esconde a parte de baixo do de trás;
    # o topo está sempre à vista, então é ele que marca a posição
    centros = caixas[:, :2] + np.stack([lados[:, 0], lados.min(1)], 1) / 2
    return grupo, caixas, lados, centros, montar_grade(centros, float(np.median(np.sqrt(lados.prod(1)))))


def _escolher(objetos, largura, altura, esperado):
    """Sem clique: fica com o item que mais se repete, de preferência arrumado em grade."""
    melhor, melhor_nota = None, 0
    vistos = set()
    for nota, i in mais_repetidos(objetos, largura, altura):
        if nota * BONUS_GRADE**2 <= melhor_nota:
            break
        grupo = frozenset(iguais_a(objetos, i).tolist())
        if grupo in vistos:
            continue
        vistos.add(grupo)
        agrupado = _agrupar(objetos, i)
        grade = agrupado[4]
        if grade:
            nota *= BONUS_GRADE
            if grade.lugares == esperado:
                nota *= BONUS_GRADE
        if nota > melhor_nota:
            melhor, melhor_nota = agrupado, nota
    return melhor


def conferir(objetos: Objetos, largura, altura, clique=None, esperado=None):
    """Devolve o Resultado, ou None se não há item no ponto clicado (ou na foto)."""
    if clique:
        referencia = item_do_clique(objetos, *clique)
        agrupado = None if referencia is None else _agrupar(objetos, referencia)
    else:
        agrupado = _escolher(objetos, largura, altura, esperado)
    if agrupado is None:
        return None
    grupo, caixas, lados, centros, grade = agrupado

    if esperado is None:
        esperado = grade.lugares if grade else len(caixas)

    vazios, resgatados = [], []
    # só aponta o lugar quando a grade explica exatamente a quantidade que falta
    if grade and grade.lugares == esperado:
        aparencia = aparencia_media(objetos, grupo)
        for centro in grade.vazios:
            perto = np.argsort(np.linalg.norm(centros - centro, axis=1))[:4]
            largo, alto = np.median(lados[perto], axis=0)
            x, y = centro[0] - largo / 2, centro[1] - min(largo, alto) / 2
            lugar = [x, y, x + largo, y + alto]
            achado = olhar_de_novo(objetos, aparencia, lugar)
            if achado is None or achado in grupo or achado in resgatados:
                vazios.append(lugar)
            else:
                resgatados.append(achado)
    if resgatados:
        caixas = np.concatenate([caixas, objetos.caixas[resgatados]])
        centros = np.concatenate([centros, objetos.centros[resgatados]])

    ordem = np.lexsort((centros[:, 0], centros[:, 1]))
    return Resultado(
        itens=[[float(v) for v in caixas[i]] for i in ordem],
        esperado=int(esperado),
        linhas=grade.linhas if grade else None,
        colunas=grade.colunas if grade else None,
        vazios=[[float(v) for v in caixa] for caixa in vazios],
    )
