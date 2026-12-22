"""Única porta para o banco. O resto do sistema chama estas funções e não conhece os modelos.

Qual banco é usado vem da variável DATABASE_URL (veja config/settings.py).
"""

import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.paginator import Paginator
from django.db import Error as ErroDoBanco
from django.db.models import Count
from django.utils import timezone

from .models import Decisao

Origem = Decisao.Origem
Situacao = Decisao.Situacao
PERIODOS = {"hoje": "Hoje", "7": "Últimos 7 dias", "30": "Últimos 30 dias", "tudo": "Tudo"}
POR_PAGINA = 50

registro = logging.getLogger(__name__)


def julgar_foto(resultado):
    """Transforma a contagem de uma foto em situação e motivo."""
    if resultado is None:
        return Situacao.CONFERIR, "nada para contar"
    return {
        "completa": (Situacao.APROVADA, "completa"),
        "falta": (Situacao.REJEITADA, "falta item"),
        "sobra": (Situacao.REJEITADA, "sobra item"),
    }[resultado["situacao"]]


def julgar_caixa(faltam, sem_tampa, duvidas):
    """A mesma regra do rastreio.js. O servidor refaz a conta em vez de confiar no veredito enviado."""
    if faltam and sem_tampa:
        return Situacao.REJEITADA, "falta item e sem tampa"
    if faltam:
        return Situacao.REJEITADA, "falta item"
    if sem_tampa:
        return Situacao.REJEITADA, "sem tampa"
    if duvidas:
        return Situacao.CONFERIR, "leitura em dúvida"
    return Situacao.APROVADA, "completa"


def _gravar(codigo, **campos):
    """Grava e diz se deu certo. Banco fora do ar não pode parar a conferência."""
    if not settings.HISTORICO_LIGADO:
        return False
    try:
        Decisao.objects.update_or_create(codigo=codigo, defaults=campos)
    except ErroDoBanco as problema:
        registro.warning("A decisão não entrou no histórico: %s. Já rodou manage.py migrate?", problema)
        return False
    return True


def registrar_foto(codigo, resultado):
    """Conferir a mesma foto de novo corrige o registro dela, não cria outro."""
    situacao, motivo = julgar_foto(resultado)
    return _gravar(
        codigo,
        origem=Origem.FOTO,
        situacao=situacao,
        motivo=motivo,
        encontrados=resultado["encontrados"] if resultado else 0,
        esperado=resultado["esperado"] if resultado else None,
    )


def registrar_caixa(lugares, faltam, sem_tampa, duvidas, condicao="", detector=""):
    situacao, motivo = julgar_caixa(faltam, sem_tampa, duvidas)
    return _gravar(
        secrets.token_urlsafe(16),
        origem=Origem.ESTEIRA,
        situacao=situacao,
        motivo=motivo,
        encontrados=lugares - faltam - duvidas,
        esperado=lugares,
        condicao=condicao,
        detector=detector,
    )


def _inicio(periodo):
    if periodo == "tudo":
        return None
    hoje = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    return hoje if periodo == "hoje" else hoje - timedelta(days=int(periodo) - 1)


def consultar(periodo="7", origem="", situacao="", pagina=1):
    """Devolve totais, motivos e uma página da lista.

    Os totais seguem o período e a origem; o filtro de situação só recorta a lista.
    """
    base = Decisao.objects.order_by()
    if inicio := _inicio(periodo):
        base = base.filter(criada_em__gte=inicio)
    if origem:
        base = base.filter(origem=origem)

    por_situacao = dict(base.values_list("situacao").annotate(Count("id")))
    totais = {s.value: por_situacao.get(s.value, 0) for s in Situacao}
    totais["total"] = sum(totais.values())
    totais["rejeicao_pct"] = round(100 * totais["rejeitada"] / totais["total"]) if totais["total"] else 0

    motivos = list(
        base.exclude(situacao=Situacao.APROVADA)
        .values("situacao", "motivo")
        .annotate(quantos=Count("id"))
        .order_by("-quantos", "motivo")
    )
    for m in motivos:
        m["pct"] = round(100 * m["quantos"] / motivos[0]["quantos"])

    lista = base.order_by(*Decisao._meta.ordering)
    if situacao:
        lista = lista.filter(situacao=situacao)
    return {"totais": totais, "motivos": motivos, "lista": Paginator(lista, POR_PAGINA).get_page(pagina)}
