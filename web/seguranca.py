from urllib.parse import urlsplit

from django.http import JsonResponse

POLITICA = (
    "default-src 'self'; img-src 'self' blob:; style-src 'self'; script-src 'self'; "
    "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


def politica_de_conteudo(proximo):
    def tratar(pedido):
        resposta = proximo(pedido)
        resposta.headers.setdefault("Content-Security-Policy", POLITICA)
        return resposta

    return tratar


def recusar_outros_sites(proximo):
    """Um site aberto em outra aba não pode gravar no histórico deste computador.

    O navegador sempre manda Origin em um POST. Programas como o curl não mandam e passam.
    """

    def tratar(pedido):
        origem = pedido.headers.get("Origin")
        if pedido.method not in ("GET", "HEAD") and origem and urlsplit(origem).netloc != pedido.get_host():
            return JsonResponse({"erro": "Pedido vindo de outro site."}, status=403)
        return proximo(pedido)

    return tratar
