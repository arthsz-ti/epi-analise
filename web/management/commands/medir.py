import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from PIL import Image

from web import analise


class Command(BaseCommand):
    help = "Mede o acerto nas cenas em 3D, em que a resposta certa é conhecida"

    def handle(self, *args, **opcoes):
        raiz = Path(settings.BASE_DIR)
        cenas = json.loads((raiz / "ferramentas/cena/medicao.json").read_text(encoding="utf-8"))
        certas = 0
        for cena in cenas:
            lugares = cena["colunas"] * cena["linhas"]
            with Image.open(raiz / "medicao" / f"{cena['nome']}.jpg") as imagem:
                r = analise.analisar(imagem.convert("RGB")).conferir(esperado=lugares)
            tem = lugares - len(cena["faltam"])
            acertou = r is not None and r["encontrados"] == tem and len(r["vazios"]) == len(cena["faltam"])
            certas += acertou
            achou = r["encontrados"] if r else 0
            self.stdout.write(f"{cena['nome']}: tem {tem} de {lugares}, achou {achou}{'' if acertou else '  <- errou'}")
        self.stdout.write(f"Acertou {certas} de {len(cenas)}")
