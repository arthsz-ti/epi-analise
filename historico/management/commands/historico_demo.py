import random
import secrets
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from historico.models import Decisao
from historico.repositorio import julgar_caixa

CODIGO = "demo-"


class Command(BaseCommand):
    help = "Enche o histórico com caixas inventadas, para ver o painel funcionando"

    def add_arguments(self, parser):
        parser.add_argument("--quantas", type=int, default=180)
        parser.add_argument("--apagar", action="store_true", help="tira do histórico só as caixas inventadas")

    def handle(self, *args, quantas, apagar, **opcoes):
        apagadas, _ = Decisao.objects.filter(codigo__startswith=CODIGO).delete()
        if apagar:
            self.stdout.write(f"{apagadas} caixas inventadas saíram do histórico.")
            return
        sorteio = random.Random(37)
        agora = timezone.now()
        novas = []
        for _ in range(quantas):
            faltam, sem_tampa, duvidas = sorteio.choices(
                [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1)], [70, 13, 9, 3, 5]
            )[0]
            situacao, motivo = julgar_caixa(faltam, sem_tampa, duvidas)
            da_esteira = sem_tampa or duvidas or sorteio.random() < 0.8
            novas.append(
                Decisao(
                    codigo=CODIGO + secrets.token_urlsafe(16),
                    origem="esteira" if da_esteira else "foto",
                    situacao=situacao,
                    motivo=motivo,
                    encontrados=6 - faltam - duvidas,
                    esperado=6,
                    condicao=sorteio.choice(["Normal", "Esteira rápida", "Luz fraca"]) if da_esteira else "",
                    detector=sorteio.choice(["Completo", "Mini"]) if da_esteira else "",
                )
            )
        Decisao.objects.bulk_create(novas)
        for d in novas:  # a data é preenchida ao criar, então o passado é escrito depois
            d.criada_em = agora - timedelta(minutes=sorteio.randint(0, 9 * 24 * 60))
        Decisao.objects.bulk_update(novas, ["criada_em"])
        self.stdout.write(f"{quantas} caixas inventadas no histórico. Para tirar: manage.py historico_demo --apagar")
