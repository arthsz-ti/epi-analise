import json
from functools import wraps

from django.conf import settings
from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from . import repositorio

LUGARES_MAXIMOS = 100


def so_com_historico(view):
    @wraps(view)
    def conferir(*args, **kwargs):
        if not settings.HISTORICO_LIGADO:
            raise Http404
        return view(*args, **kwargs)

    return conferir


def ler_filtros(dados):
    """Valor desconhecido vira o padrão: um endereço digitado errado não quebra a página."""

    def escolher(nome, aceitos, padrao):
        valor = dados.get(nome, padrao)
        return valor if valor in aceitos else padrao

    return {
        "periodo": escolher("periodo", repositorio.PERIODOS, "7"),
        "origem": escolher("origem", repositorio.Origem.values, ""),
        "situacao": escolher("situacao", repositorio.Situacao.values, ""),
    }


@require_GET
@so_com_historico
def painel(pedido):
    filtros = ler_filtros(pedido.GET)
    dados = repositorio.consultar(**filtros, pagina=pedido.GET.get("pagina", 1))
    return render(
        pedido,
        "historico/painel.html",
        {
            **dados,
            "filtros": filtros,
            "periodos": repositorio.PERIODOS.items(),
            "origens": repositorio.Origem.choices,
            "situacoes": repositorio.Situacao.choices,
        },
    )


@require_GET
@so_com_historico
def listar(pedido):
    dados = repositorio.consultar(**ler_filtros(pedido.GET), pagina=pedido.GET.get("pagina", 1))
    campos = ("origem", "situacao", "motivo", "encontrados", "esperado", "condicao", "detector", "criada_em")
    pagina = dados["lista"]
    return JsonResponse(
        {
            "totais": dados["totais"],
            "motivos": [{k: m[k] for k in ("situacao", "motivo", "quantos")} for m in dados["motivos"]],
            "pagina": pagina.number,
            "paginas": pagina.paginator.num_pages,
            "decisoes": [{c: getattr(d, c) for c in campos} for d in pagina],
        }
    )


@require_POST
@so_com_historico
def registrar_caixa(pedido):
    """Recebe da esteira o que foi contado em uma caixa."""
    try:
        dados = json.loads(pedido.body)
    except (ValueError, RecursionError):
        dados = None
    if not isinstance(dados, dict):
        return JsonResponse({"erro": "Envie um objeto JSON."}, status=400)

    numeros = [dados.get(c) for c in ("lugares", "faltam", "sem_tampa", "duvidas")]
    # type() e não isinstance(): em Python, True também é int
    if any(type(n) is not int or not 0 <= n <= LUGARES_MAXIMOS for n in numeros):
        return JsonResponse(
            {"erro": f"lugares, faltam, sem_tampa e duvidas são números inteiros de 0 a {LUGARES_MAXIMOS}."}, status=400
        )
    lugares, *problemas = numeros
    if not lugares or sum(problemas) > lugares:
        return JsonResponse({"erro": "A soma dos problemas passa do número de lugares."}, status=400)
    textos = {"condicao": dados.get("condicao", ""), "detector": dados.get("detector", "")}
    if any(not isinstance(t, str) or "\x00" in t for t in textos.values()):
        return JsonResponse({"erro": "condicao e detector são textos."}, status=400)
    if len(textos["condicao"]) > 60 or len(textos["detector"]) > 20:
        return JsonResponse({"erro": "condicao vai até 60 letras e detector até 20."}, status=400)

    if not repositorio.registrar_caixa(*numeros, **textos):
        return JsonResponse({"erro": "O banco do histórico não respondeu."}, status=503)
    return JsonResponse({}, status=201)
