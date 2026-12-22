import json
from datetime import timedelta
from unittest import mock

from django.core.management import call_command
from django.db import OperationalError
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from historico import repositorio
from historico.models import Decisao

from .test_api import foto, olhar_falso

CAIXA = {"lugares": 6, "faltam": 1, "sem_tampa": 0, "duvidas": 0, "condicao": "Normal", "detector": "Mini"}


class Base(TestCase):
    def mandar(self, corpo, **cabecalhos):
        if not isinstance(corpo, str):
            corpo = json.dumps(corpo)
        return self.client.post("/api/decisoes", corpo, content_type="application/json", headers=cabecalhos)


@mock.patch("web.analise.modelo.olhar", olhar_falso)
class DaFoto(Base):
    def test_foto_vira_registro_e_correcao_nao_duplica(self):
        dados = self.client.post("/api/fotos", {"foto": foto()}).json()
        self.assertTrue(dados["no_historico"])
        d = Decisao.objects.get()
        self.assertEqual((d.situacao, d.motivo, d.encontrados, d.esperado), ("rejeitada", "falta item", 5, 6))
        antes = d.criada_em
        self.client.post(f"/api/fotos/{dados['codigo']}/conferencia", {"esperado": 5}, content_type="application/json")
        d = Decisao.objects.get()
        self.assertEqual((d.situacao, d.esperado, d.criada_em), ("aprovada", 5, antes))

    def test_exemplo_nao_entra(self):
        r = self.client.post("/api/fotos/ovos/conferencia", {}, content_type="application/json")
        self.assertFalse(r.json()["no_historico"])
        self.assertFalse(Decisao.objects.exists())

    def test_banco_fora_do_ar_nao_para_a_conferencia(self):
        with mock.patch.object(Decisao.objects, "update_or_create", side_effect=OperationalError("fora")):
            with self.assertLogs("historico.repositorio", "WARNING"):
                r = self.client.post("/api/fotos", {"foto": foto()})
                self.assertEqual(self.mandar(CAIXA).status_code, 503)
        self.assertEqual((r.status_code, r.json()["resultado"]["encontrados"]), (200, 5))
        self.assertFalse(r.json()["no_historico"])


class DaEsteira(Base):
    def test_servidor_refaz_o_veredito(self):
        casos = {
            (0, 0, 0): ("aprovada", "completa", 6),
            (1, 0, 0): ("rejeitada", "falta item", 5),
            (0, 2, 0): ("rejeitada", "sem tampa", 6),
            (1, 1, 1): ("rejeitada", "falta item e sem tampa", 4),
            (0, 0, 6): ("conferir", "leitura em dúvida", 0),
        }
        for (faltam, sem_tampa, duvidas), certo in casos.items():
            with self.subTest(certo):
                corpo = {**CAIXA, "faltam": faltam, "sem_tampa": sem_tampa, "duvidas": duvidas, "situacao": "aprovada"}
                self.assertEqual(self.mandar(corpo).status_code, 201)
                d = Decisao.objects.latest("id")
                self.assertEqual((d.situacao, d.motivo, d.encontrados), certo)

    def test_recusa_o_que_nao_faz_sentido(self):
        ruins = [
            "", "[]", "{", "[" * 100_000, {}, {**CAIXA, "faltam": -1}, {**CAIXA, "faltam": True},
            {**CAIXA, "faltam": "1"}, {**CAIXA, "faltam": 7}, {**CAIXA, "faltam": 1.0}, {**CAIXA, "lugares": 0, "faltam": 0},
            {**CAIXA, "lugares": 10**30}, {**CAIXA, "condicao": "x" * 61}, {**CAIXA, "detector": 3},
            {**CAIXA, "condicao": "a\x00b"},
        ]  # fmt: skip
        for corpo in ruins:
            with self.subTest(str(corpo)[:60]):
                self.assertEqual(self.mandar(corpo).status_code, 400)
        self.assertFalse(Decisao.objects.exists())

    def test_outro_site_nao_grava(self):
        self.assertEqual(self.mandar(CAIXA, origin="https://exemplo.com").status_code, 403)
        self.assertEqual(self.mandar(CAIXA, origin="null").status_code, 403)
        self.assertEqual(self.mandar(CAIXA, origin="http://testserver").status_code, 201)
        self.assertEqual(Decisao.objects.count(), 1)


class Painel(Base):
    def criar(self, quantas=1, dias=0, **campos):
        padrao = {"origem": "foto", "situacao": "aprovada", "motivo": "completa", "encontrados": 6, "esperado": 6}
        for _ in range(quantas):
            d = Decisao.objects.create(codigo=f"c{Decisao.objects.count()}", **{**padrao, **campos})
            Decisao.objects.filter(pk=d.pk).update(criada_em=timezone.now() - timedelta(days=dias))

    def test_totais_motivos_e_filtros(self):
        self.criar(5)
        self.criar(3, situacao="rejeitada", motivo="falta item")
        self.criar(1, situacao="rejeitada", motivo="sem tampa", origem="esteira")
        self.criar(1, situacao="conferir", motivo="leitura em dúvida", origem="esteira")
        self.criar(2, dias=20)

        tudo = repositorio.consultar("tudo")
        self.assertEqual(
            tudo["totais"], {"aprovada": 7, "rejeitada": 4, "conferir": 1, "total": 12, "rejeicao_pct": 33}
        )
        self.assertEqual([(m["motivo"], m["quantos"], m["pct"]) for m in tudo["motivos"]][0], ("falta item", 3, 100))
        self.assertEqual(repositorio.consultar("7")["totais"]["total"], 10)
        self.assertEqual(repositorio.consultar("hoje")["totais"]["total"], 10)

        rejeitadas = repositorio.consultar("7", situacao="rejeitada")
        self.assertEqual(len(rejeitadas["lista"]), 4)
        self.assertEqual(rejeitadas["totais"]["total"], 10)
        self.assertEqual(repositorio.consultar("7", origem="esteira")["totais"]["total"], 2)

    def test_paginas(self):
        self.criar(repositorio.POR_PAGINA + 1)
        dados = self.client.get("/api/historico?pagina=2").json()
        self.assertEqual((dados["paginas"], len(dados["decisoes"])), (2, 1))
        self.assertContains(self.client.get("/historico"), "Página 1 de 2")

    def test_endereco_estranho_nao_quebra(self):
        for busca in ("periodo=99", "situacao=' OR 1=1", "origem=x", "pagina=abc", "pagina=-1", "pagina=" + "9" * 30):
            with self.subTest(busca):
                self.assertEqual(self.client.get("/historico?" + busca).status_code, 200)
                self.assertEqual(self.client.get("/api/historico?" + busca).status_code, 200)

    def test_texto_gravado_nao_vira_html(self):
        self.mandar({**CAIXA, "condicao": "<script>alert(1)</script>"})
        resposta = self.client.get("/historico")
        self.assertNotContains(resposta, "<script>")
        self.assertContains(resposta, "&lt;script&gt;")

    def test_demo_entra_e_sai_sem_mexer_no_resto(self):
        self.criar()
        call_command("historico_demo", quantas=20, stdout=mock.Mock())
        call_command("historico_demo", quantas=20, stdout=mock.Mock())
        self.assertEqual(Decisao.objects.count(), 21)
        self.assertContains(self.client.get("/historico"), "rejeitadas")
        call_command("historico_demo", apagar=True, stdout=mock.Mock())
        self.assertEqual(Decisao.objects.count(), 1)


@override_settings(HISTORICO_LIGADO=False)
class Desligado(SimpleTestCase):
    """SimpleTestCase proíbe usar o banco: se alguma tela tentasse, o teste cairia."""

    def test_nada_do_historico_aparece(self):
        for endereco in ("/historico", "/api/historico"):
            self.assertEqual(self.client.get(endereco).status_code, 404)
        self.assertEqual(self.client.post("/api/decisoes", CAIXA, content_type="application/json").status_code, 404)
        self.assertNotContains(self.client.get("/"), "Histórico")
        self.assertNotContains(self.client.get("/ajuda"), "Histórico")

    @mock.patch("web.analise.modelo.olhar", olhar_falso)
    def test_foto_continua_funcionando(self):
        r = self.client.post("/api/fotos", {"foto": foto()})
        self.assertEqual((r.status_code, r.json()["no_historico"]), (200, False))


class Ajuda(SimpleTestCase):
    def test_pagina(self):
        self.assertContains(self.client.get("/ajuda"), "Se algo não funcionar")
