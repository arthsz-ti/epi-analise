import json
import math

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from visao.modelo import ModeloAusente

from . import analise as servico

ESPERADO_MAXIMO = 999


class PedidoInvalido(Exception):
    pass


def erro(mensagem, status):
    return JsonResponse({"erro": mensagem}, status=status)


def ler_opcoes(dados):
    """Lê x, y e esperado; todos são opcionais, mas x e y andam juntos."""

    def numero(nome):
        valor = dados.get(nome)
        if valor in (None, ""):
            return None
        try:
            valor = float(valor)
        except (TypeError, ValueError, OverflowError):
            raise PedidoInvalido(f"O campo {nome} precisa ser um número.") from None
        if not math.isfinite(valor):
            raise PedidoInvalido(f"O campo {nome} precisa ser um número.")
        return valor

    x, y, esperado = numero("x"), numero("y"), numero("esperado")
    if (x is None) != (y is None):
        raise PedidoInvalido("Envie x e y juntos.")
    if esperado is not None and (esperado != int(esperado) or not 1 <= esperado <= ESPERADO_MAXIMO):
        raise PedidoInvalido(f"O campo esperado vai de 1 a {ESPERADO_MAXIMO}.")
    return {"clique": None if x is None else (x, y), "esperado": None if esperado is None else int(esperado)}


@require_GET
def pagina(pedido):
    return render(pedido, "web/pagina.html", {"exemplos": servico.exemplos().values()})


# Os dois endereços abaixo não usam cookie nem login, então podem ser chamados
# de qualquer programa e não precisam de proteção contra CSRF.


@require_POST
def enviar_foto(pedido):
    foto = pedido.FILES.get("foto")
    if foto is None:
        return erro("Envie a foto no campo foto.", 400)
    if foto.size > settings.FOTO_MAXIMA:
        return erro("A foto passa de 12 MB. Envie uma versão menor.", 413)
    try:
        opcoes = ler_opcoes(pedido.POST)
        analise = servico.analisar(servico.abrir_foto(foto))
    except (PedidoInvalido, servico.FotoInvalida) as problema:
        return erro(str(problema), 400)
    except servico.Ocupado:
        return erro("Há outras fotos na fila. Tente de novo em alguns segundos.", 503)
    except ModeloAusente as problema:
        return erro(str(problema), 503)
    return JsonResponse(
        {
            "codigo": servico.guardar(analise),
            "largura": analise.largura,
            "altura": analise.altura,
            "resultado": analise.conferir(**opcoes),
        }
    )


@require_POST
def conferir_de_novo(pedido, codigo):
    analise = servico.buscar(codigo)
    if analise is None:
        return erro("Essa foto já saiu da memória. Envie de novo.", 404)
    try:
        dados = json.loads(pedido.body or b"{}")
        if not isinstance(dados, dict):
            raise PedidoInvalido("Envie um objeto JSON.")
        opcoes = ler_opcoes(dados)
    except (ValueError, UnicodeDecodeError, RecursionError):
        return erro("O corpo do pedido não é um JSON válido.", 400)
    except PedidoInvalido as problema:
        return erro(str(problema), 400)
    return JsonResponse(
        {
            "codigo": codigo,
            "largura": analise.largura,
            "altura": analise.altura,
            "resultado": analise.conferir(**opcoes),
        }
    )
