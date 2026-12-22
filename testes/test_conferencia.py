import unittest

import numpy as np

from visao.conferencia import conferir
from visao.itens import Objetos, agrupar_palpites, iguais_a

A, B = np.eye(8)[0], np.eye(8)[1]


def objetos(centros, lado=60, vetores=None, apoio=20):
    c = np.array(centros, "f4")
    vetores = np.array([A] * len(c) if vetores is None else vetores, "f4")
    return Objetos(np.concatenate([c - lado / 2, c + lado / 2], 1), vetores, np.full(len(c), apoio))


CAIXA = [(150 + 100 * c, 150 + 100 * l) for l in range(2) for c in range(3)]


class Conferencia(unittest.TestCase):
    def test_falta_um_e_mostra_onde(self):
        r = conferir(objetos(CAIXA[:4] + CAIXA[5:]), 600, 500)
        self.assertEqual((r.encontrados, r.esperado, r.situacao), (5, 6, "falta"))
        x1, y1, x2, y2 = r.vazios[0]
        self.assertAlmostEqual((x1 + x2) / 2, 250, delta=3)
        self.assertAlmostEqual((y1 + y2) / 2, 250, delta=3)

    def test_completa(self):
        r = conferir(objetos(CAIXA), 600, 500)
        self.assertEqual((r.encontrados, r.situacao, r.vazios), (6, "completa", []))

    def test_sobra(self):
        self.assertEqual(conferir(objetos(CAIXA), 600, 500, esperado=5).situacao, "sobra")

    def test_nao_inventa_lugar_quando_a_grade_nao_explica(self):
        r = conferir(objetos(CAIXA), 600, 500, esperado=8)
        self.assertEqual((r.situacao, r.vazios), ("falta", []))

    def test_item_diferente_no_lugar_nao_conta(self):
        r = conferir(objetos(CAIXA, vetores=[A] * 5 + [B]), 600, 500, esperado=6)
        self.assertEqual((r.encontrados, len(r.vazios)), (5, 1))

    def test_clique_escolhe_o_outro_item(self):
        outros = [(450, 420), (530, 420)]
        r = conferir(objetos(CAIXA + outros, vetores=[A] * 6 + [B] * 2), 600, 500, clique=(450, 420))
        self.assertEqual(r.encontrados, 2)

    def test_clique_no_vazio(self):
        self.assertIsNone(conferir(objetos(CAIXA), 600, 500, clique=(5, 5)))

    def test_foto_sem_objetos(self):
        self.assertIsNone(conferir(objetos(np.zeros((0, 2)), vetores=np.zeros((0, 8))), 600, 500))


class Itens(unittest.TestCase):
    def test_palpites_repetidos_viram_uma_caixa(self):
        sorte = np.random.default_rng(1)
        base = np.array([[50, 50, 110, 110], [200, 50, 260, 110]])
        caixas = np.repeat(base, 10, 0) + sorte.normal(0, 1, (20, 4))
        vetores = np.repeat(np.array([A, B]), 10, 0)
        o = agrupar_palpites(caixas, vetores, 400, 300)
        self.assertEqual(len(o), 2)
        self.assertEqual(sorted(o.apoio), [10, 10])

    def test_palpite_solto_e_descartado(self):
        o = agrupar_palpites(np.array([[10, 10, 50, 50.0]]), np.array([A]), 400, 300)
        self.assertEqual(len(o), 0)

    def test_nao_conta_o_mesmo_item_duas_vezes(self):
        o = objetos([(100, 100), (108, 104), (300, 100)])
        self.assertEqual(len(iguais_a(o, 0)), 2)
