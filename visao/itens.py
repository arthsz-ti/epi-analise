"""Encontra os itens que se repetem numa foto.

O modelo devolve 3.600 palpites de caixa por foto, muitos deles sobre o mesmo
objeto. Quando vários palpites concordam, há mesmo um objeto ali: essa
quantidade de palpites é o "apoio" da caixa.

A aparência de cada objeto é comparada depois de descontar a média da foto.
Sem isso, tudo na mesma cena parece um pouco igual (mesma luz, mesmo fundo).
"""

from dataclasses import dataclass

import numpy as np

CONCORDANCIA = 0.7
APOIO_MINIMO = 4
AREA_MAXIMA = 0.5
SEMELHANCA = 0.55
TAMANHO = (0.6, 1.65)
FORMATO = 1.7
PESO_AREA = 0.15
DEGRAU = 0.08
CERTEZA = 0.8
SEGUNDA_CHANCE = 0.7


@dataclass
class Objetos:
    caixas: np.ndarray  # x1, y1, x2, y2 em pixels
    vetores: np.ndarray  # aparência de cada caixa, norma 1
    apoio: np.ndarray

    def __len__(self):
        return len(self.caixas)

    @property
    def centros(self):
        return (self.caixas[:, :2] + self.caixas[:, 2:]) / 2

    @property
    def lados(self):
        return np.maximum(self.caixas[:, 2:] - self.caixas[:, :2], 1e-6)

    @property
    def areas(self):
        return self.lados.prod(1)


def intersecao(a, b):
    inicio = np.maximum(a[:, None, :2], b[None, :, :2])
    fim = np.minimum(a[:, None, 2:], b[None, :, 2:])
    return np.clip(fim - inicio, 0, None).prod(2)


def iou(a, b):
    comum = intersecao(a, b)
    area_a = (a[:, 2:] - a[:, :2]).prod(1)
    area_b = (b[:, 2:] - b[:, :2]).prod(1)
    return comum / (area_a[:, None] + area_b[None] - comum + 1e-9)


def agrupar_palpites(caixas, vetores, largura, altura):
    """Junta os palpites que falam do mesmo objeto numa caixa só."""
    vetores = vetores.astype("f4") - vetores.astype("f4").mean(0)
    caixas = np.clip(caixas.astype("f4"), 0, [largura, altura, largura, altura])
    lados = caixas[:, 2:] - caixas[:, :2]
    uteis = (lados.min(1) > 3) & (lados.prod(1) < AREA_MAXIMA * largura * altura)
    caixas, vetores = caixas[uteis], vetores[uteis]
    if not len(caixas):
        return Objetos(np.zeros((0, 4), "f4"), np.zeros((0, vetores.shape[1]), "f4"), np.zeros(0, "i4"))

    sobreposicao = np.concatenate([iou(parte, caixas) for parte in np.array_split(caixas, 8) if len(parte)])
    concorda = sobreposicao > CONCORDANCIA
    apoio = concorda.sum(1)

    livres = apoio >= APOIO_MINIMO
    juntas, aparencias, apoios = [], [], []
    for i in np.argsort(-apoio, kind="stable"):
        if not livres[i]:
            continue
        juntas.append(np.median(caixas[concorda[i]], axis=0))
        aparencias.append(vetores[concorda[i]].mean(0))
        apoios.append(apoio[i])
        livres &= sobreposicao[i] < 0.5
    if not juntas:
        return Objetos(np.zeros((0, 4), "f4"), np.zeros((0, vetores.shape[1]), "f4"), np.zeros(0, "i4"))
    aparencias = np.stack(aparencias)
    aparencias /= np.linalg.norm(aparencias, axis=1, keepdims=True)
    return Objetos(np.stack(juntas), aparencias, np.array(apoios))


def _parecidos(objetos, i):
    """Notas de semelhança com o item i; zero para o que não serve."""
    semelhanca = objetos.vetores @ objetos.vetores[i]
    lados = objetos.lados / objetos.lados[i]
    tamanho = np.sqrt(lados.prod(1))
    formato = lados[:, 0] / lados[:, 1]
    serve = (
        (semelhanca >= SEMELHANCA)
        & (tamanho > TAMANHO[0])
        & (tamanho < TAMANHO[1])
        & (formato < FORMATO)
        & (formato > 1 / FORMATO)
    )
    return np.where(serve, semelhanca, 0)


def _corte(semelhancas):
    """Onde terminam os iguais e começam os só parecidos.

    Os iguais ficam juntos no topo. Se a semelhança cai de repente, o que vem
    depois da queda é outra coisa: o encaixe da cartela, a sombra, a tampa.
    """
    ordem = np.sort(semelhancas)[::-1]
    # quem passa de CERTEZA nunca é cortado
    quedas = np.where(ordem[1:] < CERTEZA, ordem[:-1] - ordem[1:], 0)
    if not len(quedas) or quedas.max() < DEGRAU:
        return SEMELHANCA
    return ordem[int(np.argmax(quedas))]


def iguais_a(objetos, i):
    """Índices de todos os itens iguais ao item i, sem contar nada duas vezes."""
    semelhanca = _parecidos(objetos, i)
    nota = semelhanca * np.log2(1 + objetos.apoio)
    nota[i] = np.inf
    restantes = np.where(semelhanca > 0)[0]
    restantes = restantes[np.argsort(-nota[restantes], kind="stable")]
    comum = intersecao(objetos.caixas[restantes], objetos.caixas[restantes])
    areas = objetos.areas[restantes]
    escolhidos = []
    for k in range(len(restantes)):
        junto = comum[k, escolhidos]
        dentro = junto / np.minimum(areas[k], areas[escolhidos])
        coincide = junto / (areas[k] + areas[escolhidos] - junto)
        # garrafas em fila se cobrem bastante na foto sem ser a mesma garrafa
        if not escolhidos or (dentro.max() < 0.62 and coincide.max() < 0.42):
            escolhidos.append(k)
    escolhidos = restantes[escolhidos]
    # compara de novo com a aparência média do grupo, mais confiável que um item só
    media = aparencia_media(objetos, escolhidos)
    semelhanca = objetos.vetores[escolhidos] @ media
    return escolhidos[semelhanca >= _corte(semelhanca)]


def aparencia_media(objetos, grupo):
    media = np.median(objetos.vetores[grupo], axis=0)
    return media / max(np.linalg.norm(media), 1e-9)


def _forca(objetos, i):
    """Quanto o item i parece ser 'a coisa que se repete' na foto."""
    grupo = iguais_a(objetos, i)
    semelhanca = objetos.vetores[grupo] @ objetos.vetores[i]
    repeticao = (semelhanca * np.log2(1 + objetos.apoio[grupo])).sum()
    # o objeto inteiro vale mais que uma parte dele, como a tampa ou o rótulo
    return float(repeticao * np.sqrt(np.log2(1 + objetos.apoio[i])) * objetos.areas[i] ** PESO_AREA)


def item_do_clique(objetos, x, y):
    """O objeto que a pessoa quis apontar, ou None se não há nada ali."""
    dentro = np.where(
        (objetos.caixas[:, 0] <= x)
        & (objetos.caixas[:, 2] >= x)
        & (objetos.caixas[:, 1] <= y)
        & (objetos.caixas[:, 3] >= y)
    )[0]
    if not len(dentro):
        return None
    afastamento = np.abs((objetos.centros[dentro] - [x, y]) / objetos.lados[dentro]).max(1)
    notas = [_forca(objetos, i) * (1.2 - a) for i, a in zip(dentro, afastamento)]
    return int(dentro[int(np.argmax(notas))])


def mais_repetidos(objetos, largura, altura, quantos=12):
    """Candidatos a item principal da foto, do mais forte para o mais fraco."""
    candidatos = []
    for i in range(len(objetos)):
        grupo = iguais_a(objetos, i)
        caixas = objetos.caixas[grupo]
        # pedaços de mesa e parede também se repetem, mas encostam na borda da foto
        na_borda = (caixas[:, :2] <= 3).any(1) | (caixas[:, 2:] >= [largura - 3, altura - 3]).any(1)
        fundo = 0.2 if na_borda.all() else 1
        candidatos.append((_forca(objetos, i) * (1 - 0.6 * na_borda.mean()) * fundo, i))
    return sorted(candidatos, reverse=True)[:quantos]


def olhar_de_novo(objetos, grupo_vetor, caixa):
    """Procura no lugar previsto um item que passou batido por estar torto ou coberto."""
    semelhanca = objetos.vetores @ grupo_vetor
    encaixe = iou(np.asarray([caixa], "f4"), objetos.caixas)[0]
    serve = (encaixe > 0.35) & (semelhanca > SEGUNDA_CHANCE)
    return int(np.argmax(np.where(serve, semelhanca * encaixe, -1))) if serve.any() else None
