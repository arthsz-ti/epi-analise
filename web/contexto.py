from django.conf import settings


def menu(pedido):
    return {"historico_ligado": settings.HISTORICO_LIGADO}
