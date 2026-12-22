from django.core.management.base import BaseCommand
from PIL import Image

from web import analise


class Command(BaseCommand):
    help = "Analisa as fotos de exemplo e guarda o resultado, para abrirem na hora"

    def handle(self, *args, **opcoes):
        pasta = analise.DADOS.parent / "static/web/exemplos"
        for codigo in analise.exemplos():
            with Image.open(pasta / f"{codigo}.jpg") as imagem:
                feita = analise.analisar(imagem.convert("RGB"))
            analise.salvar_exemplo(codigo, feita)
            r = feita.conferir()
            self.stdout.write(f"{codigo}: {r['encontrados']} de {r['esperado']} ({r['situacao']})")
