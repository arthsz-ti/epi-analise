from django.urls import path

from . import views

urlpatterns = [
    path("", views.pagina, name="pagina"),
    path("ajuda", views.ajuda, name="ajuda"),
    path("api/fotos", views.enviar_foto, name="enviar_foto"),
    path("api/fotos/<str:codigo>/conferencia", views.conferir_de_novo, name="conferir"),
]
