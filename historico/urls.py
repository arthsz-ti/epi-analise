from django.urls import path

from . import views

urlpatterns = [
    path("historico", views.painel, name="historico"),
    path("api/historico", views.listar, name="listar_historico"),
    path("api/decisoes", views.registrar_caixa, name="registrar_caixa"),
]
