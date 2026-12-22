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
