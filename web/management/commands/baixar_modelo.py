from django.core.management.base import BaseCommand

from visao import modelo


class Command(BaseCommand):
    help = "Baixa o modelo de visão (155 MB, uma vez só) e guarda a parte usada, de 95 MB"

    def handle(self, *args, **opcoes):
        modelo.baixar(self.stdout.write)
