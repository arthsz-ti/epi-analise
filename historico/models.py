from django.db import models


class Decisao(models.Model):
    """Uma caixa conferida. A foto não entra aqui, só o que foi decidido."""

    class Origem(models.TextChoices):
        FOTO = "foto", "Foto"
        ESTEIRA = "esteira", "Esteira"

    class Situacao(models.TextChoices):
        APROVADA = "aprovada", "Aprovada"
        REJEITADA = "rejeitada", "Rejeitada"
        CONFERIR = "conferir", "Para conferir"

    codigo = models.CharField(max_length=40, unique=True)
    origem = models.CharField(max_length=10, choices=Origem)
    situacao = models.CharField(max_length=10, choices=Situacao)
    motivo = models.CharField(max_length=40)
    encontrados = models.PositiveIntegerField()
    esperado = models.PositiveIntegerField(null=True)
    condicao = models.CharField(max_length=60, blank=True)
    detector = models.CharField(max_length=20, blank=True)
    criada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criada_em", "-id"]
        indexes = [
            models.Index(fields=["criada_em"], name="decisao_data"),
            models.Index(fields=["situacao", "criada_em"], name="decisao_situacao_data"),
        ]
