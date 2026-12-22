"""Descobre a arrumação dos itens e aponta o lugar que ficou vazio.

Caixas e bandejas têm linhas e colunas. A partir dos itens encontrados, a grade
é montada de vizinho em vizinho e ajustada por uma homografia, que também
acompanha fotos tiradas de lado. Célula da grade sem item é um lugar vazio.
"""

from dataclasses import dataclass, field

import numpy as np

# primeiro os vizinhos colados; depois os saltos, para passar por cima de um lugar vazio
ANDAR = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1), (2, 0), (-2, 0), (0, 2), (0, -2))
PARTIDAS = 8
FOLGA = 0.44  # distância aceita entre o previsto e o encontrado, em passos da grade


@dataclass
class Grade:
    linhas: int
    colunas: int
    vazios: list = field(default_factory=list)  # centros x, y

    @property
    def lugares(self):
        return self.linhas * self.colunas


def ajustar_homografia(origem, destino):
    """Transformação de perspectiva por mínimos quadrados, com pontos normalizados."""

    def normalizar(pontos):
        centro = pontos.mean(0)
        escala = np.sqrt(2) / max(np.linalg.norm(pontos - centro, axis=1).mean(), 1e-9)
        matriz = np.array([[escala, 0, -escala * centro[0]], [0, escala, -escala * centro[1]], [0, 0, 1]])
        return (pontos - centro) * escala, matriz

    a, ta = normalizar(np.asarray(origem, float))
    b, tb = normalizar(np.asarray(destino, float))
    zeros, uns = np.zeros(len(a)), np.ones(len(a))
    sistema = np.concatenate(
        [
            np.stack([a[:, 0], a[:, 1], uns, zeros, zeros, zeros, -b[:, 0] * a[:, 0], -b[:, 0] * a[:, 1], -b[:, 0]], 1),
            np.stack([zeros, zeros, zeros, a[:, 0], a[:, 1], uns, -b[:, 1] * a[:, 0], -b[:, 1] * a[:, 1], -b[:, 1]], 1),
        ]
    )
    solucao = np.linalg.svd(sistema)[2][-1].reshape(3, 3)
    return np.linalg.inv(tb) @ solucao @ ta


def ajustar_afim(origem, destino):
    a = np.column_stack([np.asarray(origem, float), np.ones(len(origem))])
    solucao = np.linalg.lstsq(a, np.asarray(destino, float), rcond=None)[0]
    return np.vstack([solucao.T, [0, 0, 1]])


def projetar(matriz, celulas):
    pontos = np.column_stack([np.asarray(celulas, float), np.ones(len(celulas))]) @ matriz.T
    return pontos[:, :2] / pontos[:, 2:]


def _espalhar(centros, inicio, passo_a, passo_b):
    """Numera os itens (coluna, linha) andando de vizinho em vizinho."""
    celulas = {inicio: (0, 0)}
    ocupadas = {(0, 0): inicio}
    passos = {inicio: (passo_a, passo_b)}
    fila = [inicio]
    while fila:
        atual = fila.pop(0)
        a, b = passos[atual]
        coluna, linha = celulas[atual]
        for dc, dl in ANDAR:
            passo = dc * a + dl * b
            celula = (coluna + dc, linha + dl)
            if celula in ocupadas:
                continue
            distancias = np.linalg.norm(centros - (centros[atual] + passo), axis=1)
            vizinho = int(np.argmin(distancias))
            if vizinho in celulas or distancias[vizinho] > FOLGA * min(np.linalg.norm(a), np.linalg.norm(b)):
                continue
            andou = centros[vizinho] - centros[atual]
            novo_a = (a + andou / dc) / 2 if dc and not dl else a
            novo_b = (b + andou / dl) / 2 if dl and not dc else b
            celulas[vizinho], ocupadas[celula] = celula, vizinho
            passos[vizinho] = (novo_a, novo_b)
            fila.append(vizinho)
    return celulas


def montar_grade(centros, tamanho):
    """Devolve a Grade, ou None quando os itens não estão arrumados em linhas e colunas.

    tamanho é o lado típico de um item: lugares vizinhos nunca ficam mais
    próximos do que uma fração dele.
    """
    centros = np.asarray(centros, float)
    total = len(centros)
    if total < 3:
        return None

    melhor = None
    # os itens do meio têm mais vizinhos; alguns deles bastam como ponto de partida
    do_meio = np.argsort(np.linalg.norm(centros - np.median(centros, axis=0), axis=1))
    for inicio in map(int, do_meio[:PARTIDAS]):
        vetores = centros - centros[inicio]
        distancias = np.linalg.norm(vetores, axis=1)
        perto = [j for j in np.argsort(distancias)[1:7] if distancias[j] > 0.45 * tamanho]
        for ja in perto:
            for jb in perto:
                # colunas andam para a direita, linhas para baixo
                a = vetores[ja] if vetores[ja][0] > 0 else -vetores[ja]
                b = vetores[jb] if vetores[jb][1] > 0 else -vetores[jb]
                if a[0] <= 0 or b[1] <= 0 or abs(a[1]) > abs(a[0]) or abs(b[0]) > 1.1 * abs(b[1]):
                    continue
                # fileiras desencontradas (4, 3, 4...) não têm uma quantidade certa de lugares
                if abs(a @ b) > 0.4 * min(a @ a, b @ b):
                    continue
                celulas = _espalhar(centros, inicio, a, b)
                if len(celulas) < total:
                    continue
                posicoes = np.array([celulas[k] for k in range(total)])
                posicoes = posicoes - posicoes.min(0)
                colunas, linhas = posicoes.max(0) + 1
                if min(colunas, linhas) < 2 or total < 0.6 * colunas * linhas:
                    continue
                ajuste = ajustar_homografia if total >= 6 else ajustar_afim
                matriz = ajuste(posicoes, centros)
                erro = np.linalg.norm(projetar(matriz, posicoes) - centros, axis=1).max()
                passo = min(np.linalg.norm(a), np.linalg.norm(b))
                if not np.isfinite(erro) or erro > FOLGA * passo:
                    continue
                nota = (colunas * linhas, erro / passo)
                if melhor is None or nota < melhor[0]:
                    melhor = (nota, posicoes, matriz, int(linhas), int(colunas))
    if melhor is None:
        return None

    _, posicoes, matriz, linhas, colunas = melhor
    ocupadas = {tuple(p) for p in posicoes}
    livres = [(c, l) for l in range(linhas) for c in range(colunas) if (c, l) not in ocupadas]
    vazios = projetar(matriz, livres).tolist() if livres else []
    return Grade(linhas, colunas, vazios)
