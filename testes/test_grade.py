import unittest

import numpy as np

from visao.grade import montar_grade, projetar


def lugares(linhas, colunas, faltam=()):
    return [(c, l) for l in range(linhas) for c in range(colunas) if l * colunas + c not in faltam]


FRENTE = np.array([[100, 0, 50], [0, 100, 50], [0, 0, 1.0]])
DE_LADO = np.array([[90, -25, 200], [20, 70, 80], [0.02, 0.05, 1.0]])


class Grade(unittest.TestCase):
    def conferir(self, matriz, linhas, colunas, faltam):
        grade = montar_grade(projetar(matriz, lugares(linhas, colunas, faltam)), 60)
        self.assertEqual((grade.linhas, grade.colunas), (linhas, colunas))
        certos = projetar(matriz, [(i % colunas, i // colunas) for i in faltam]) if faltam else []
        self.assertEqual(len(grade.vazios), len(faltam))
        for certo in certos:
            self.assertLess(np.linalg.norm(np.array(grade.vazios) - certo, axis=1).min(), 8)

    def test_caixa_completa(self):
        self.conferir(FRENTE, 2, 3, ())

    def test_falta_no_canto(self):
        self.conferir(FRENTE, 2, 3, (5,))

    def test_falta_no_meio(self):
        self.conferir(FRENTE, 4, 5, (7, 12))

    def test_foto_de_lado(self):
        self.conferir(DE_LADO, 3, 4, (6,))

    def test_item_ilhado_por_lugares_vazios(self):
        # o primeiro item da fileira de cima não tem vizinho colado
        self.conferir(FRENTE, 2, 4, (1, 4))

    def test_itens_um_pouco_fora_do_lugar(self):
        pontos = projetar(FRENTE, lugares(3, 4, (5,)))
        pontos += np.random.default_rng(3).normal(0, 5, pontos.shape)
        grade = montar_grade(pontos, 60)
        self.assertEqual((grade.lugares, len(grade.vazios)), (12, 1))

    def test_fileiras_desencontradas_nao_sao_grade(self):
        pontos = [(x * 100 + (y % 2) * 50, y * 87) for y in range(3) for x in range(4 - y % 2)]
        self.assertIsNone(montar_grade(pontos, 60))

    def test_itens_espalhados_nao_sao_grade(self):
        self.assertIsNone(montar_grade([(0, 0), (170, 40), (60, 190), (310, 260), (20, 420)], 50))

    def test_poucos_itens(self):
        self.assertIsNone(montar_grade([(0, 0), (100, 0)], 50))
