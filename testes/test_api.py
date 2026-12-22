import io
import json
from unittest import mock

import numpy as np
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from PIL import Image

from visao.modelo import ModeloAusente
from web import analise


def foto(tamanho=(600, 400), formato="JPEG"):
    saida = io.BytesIO()
    Image.new("RGB", tamanho, "white").save(saida, formato)
    return SimpleUploadedFile("foto.jpg", saida.getvalue())


def olhar_falso(imagem):
    """Cinco itens numa caixa de seis, cada um visto por dez palpites."""
    centros = [(150, 150), (250, 150), (350, 150), (150, 250), (350, 250)]
    caixas = np.repeat([[x - 30, y - 30, x + 30, y + 30] for x, y in centros], 10, 0)
    fundo = np.tile([0, 0, 5000, 5000], (50, 1))
    return np.concatenate([caixas, fundo]), np.repeat(np.eye(8)[:2], 50, 0)


@mock.patch("web.analise.modelo.olhar", olhar_falso)
class EnviarFoto(TestCase):
    def test_conta_e_aponta_o_vazio(self):
        resposta = self.client.post("/api/fotos", {"foto": foto()})
        self.assertEqual(resposta.status_code, 200)
        r = resposta.json()["resultado"]
        self.assertEqual((r["encontrados"], r["esperado"], r["situacao"], len(r["vazios"])), (5, 6, "falta", 1))

    def test_confere_de_novo_sem_reenviar(self):
        codigo = self.client.post("/api/fotos", {"foto": foto()}).json()["codigo"]
        r = self.client.post(
            f"/api/fotos/{codigo}/conferencia", json.dumps({"esperado": 5}), content_type="application/json"
        ).json()["resultado"]
        self.assertEqual(r["situacao"], "completa")

    def test_recusa_o_que_nao_e_foto(self):
        falso = SimpleUploadedFile("foto.jpg", b"<svg onload=alert(1)>")
        self.assertEqual(self.client.post("/api/fotos", {"foto": falso}).status_code, 400)

    def test_recusa_sem_foto(self):
        self.assertEqual(self.client.post("/api/fotos").status_code, 400)

    @override_settings(FOTO_MAXIMA=100)
    def test_recusa_foto_grande(self):
        self.assertEqual(self.client.post("/api/fotos", {"foto": foto()}).status_code, 413)

    def test_recusa_foto_com_pixels_demais(self):
        with mock.patch("web.analise.PIXELS_MAXIMOS", 1000):
            self.assertEqual(self.client.post("/api/fotos", {"foto": foto()}).status_code, 400)

    def test_recusa_opcoes_erradas(self):
        for opcoes in ({"esperado": "0"}, {"esperado": "1.5"}, {"esperado": "nan"}, {"x": "3"}, {"x": "a", "y": "2"}):
            with self.subTest(opcoes):
                self.assertEqual(self.client.post("/api/fotos", {"foto": foto(), **opcoes}).status_code, 400)

    def test_fila_cheia(self):
        with mock.patch("web.analise._fila.acquire", return_value=False):
            self.assertEqual(self.client.post("/api/fotos", {"foto": foto()}).status_code, 503)

    def test_sem_modelo_explica_o_que_fazer(self):
        with mock.patch("web.analise.modelo.olhar", side_effect=ModeloAusente("Rode antes: baixar_modelo")):
            resposta = self.client.post("/api/fotos", {"foto": foto()})
        self.assertEqual(resposta.status_code, 503)
        self.assertIn("baixar_modelo", resposta.json()["erro"])


class Exemplos(SimpleTestCase):
    CERTO = {
        "leite-falta-1": (5, 6, 1),
        "latas-faltam-2": (18, 20, 2),
        "cupcakes": (4, 6, 2),
        "ovos": (12, 12, 0),
        "bagels": (6, 6, 0),
        "leite-completa": (6, 6, 0),
    }

    def test_todos_os_exemplos(self):
        self.assertEqual(set(self.CERTO), set(analise.exemplos()))
        for codigo, certo in self.CERTO.items():
            with self.subTest(codigo):
                corpo = {"esperado": analise.exemplos()[codigo].get("esperado")}
                r = self.client.post(
                    f"/api/fotos/{codigo}/conferencia", json.dumps(corpo), content_type="application/json"
                ).json()["resultado"]
                self.assertEqual((r["encontrados"], r["esperado"], len(r["vazios"])), certo)

    def test_codigo_desconhecido(self):
        resposta = self.client.post("/api/fotos/nada/conferencia", "{}", content_type="application/json")
        self.assertEqual(resposta.status_code, 404)

    def test_corpo_invalido(self):
        gigante = '{"esperado": 1' + "0" * 400 + "}"
        for corpo in ("[1]", "{", '{"x": 1}', '{"esperado": [1]}', gigante, "[" * 100_000):
            with self.subTest(corpo):
                resposta = self.client.post("/api/fotos/ovos/conferencia", corpo, content_type="application/json")
                self.assertEqual(resposta.status_code, 400)

    def test_pagina(self):
        resposta = self.client.get("/")
        self.assertContains(resposta, "Caixa de leite")
        self.assertIn("default-src 'self'", resposta.headers["Content-Security-Policy"])
