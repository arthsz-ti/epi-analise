"""Baixa e roda o OWLv2 (Google, licença Apache 2.0) no próprio computador.

O modelo completo compara imagem com texto. Aqui só interessa a metade que olha
a imagem, então o arquivo é recortado depois do download.
"""

import hashlib
import os
import threading
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

REVISAO = "7516a13d8548c538079085d51907b8921e490dc8"
ENDERECO = f"https://huggingface.co/onnx-community/owlv2-base-patch16-ensemble-ONNX/resolve/{REVISAO}/onnx/model_quantized.onnx"
SHA256 = "88efc8080e992f8a600c069f2cf5a33b5012dff048c1fe1991e94cdb4e3127c5"
PASTA = Path(os.environ.get("PASTA_MODELO", Path(__file__).resolve().parent.parent / "modelos"))
ARQUIVO = PASTA / "owlv2-visao.onnx"

SAIDAS = ["/class_head/Div_output_0", "pred_boxes"]
LADO = 960
MEDIA = np.array([0.48145466, 0.4578275, 0.40821073], "f4")
DESVIO = np.array([0.26862954, 0.26130258, 0.27577711], "f4")

_trava = threading.Lock()
_sessao = None


class ModeloAusente(Exception):
    pass


def baixar(avisar=print):
    if ARQUIVO.exists():
        avisar(f"Modelo já está em {ARQUIVO}")
        return
    from onnx.utils import extract_model

    PASTA.mkdir(parents=True, exist_ok=True)
    completo = PASTA / "completo.parcial"
    recortado = PASTA / "recorte.parcial.onnx"
    try:
        resumo = hashlib.sha256()
        with urllib.request.urlopen(ENDERECO, timeout=60) as resposta, open(completo, "wb") as destino:
            total = int(resposta.headers.get("content-length", 0))
            baixado = marco = 0
            while bloco := resposta.read(1 << 20):
                destino.write(bloco)
                resumo.update(bloco)
                baixado += len(bloco)
                if total and baixado * 10 // total > marco:
                    marco = baixado * 10 // total
                    avisar(f"{marco * 10}% de {total >> 20} MB")
        if resumo.hexdigest() != SHA256:
            raise RuntimeError("O arquivo baixado não confere com o esperado. Tente de novo.")
        extract_model(str(completo), str(recortado), ["pixel_values"], SAIDAS, check_model=False)
        recortado.replace(ARQUIVO)
        avisar(f"Pronto: {ARQUIVO}")
    finally:
        completo.unlink(missing_ok=True)
        recortado.unlink(missing_ok=True)


def _abrir():
    global _sessao
    if _sessao is None:
        if not ARQUIVO.exists():
            raise ModeloAusente("Rode antes: python manage.py baixar_modelo")
        import onnxruntime

        _sessao = onnxruntime.InferenceSession(str(ARQUIVO), providers=["CPUExecutionProvider"])
    return _sessao


def olhar(imagem):
    """Devolve as caixas (em pixels) e a aparência de cada palpite do modelo."""
    imagem = imagem.convert("RGB")
    lado = max(imagem.size)
    quadro = Image.new("RGB", (lado, lado), (128, 128, 128))
    quadro.paste(imagem, (0, 0))
    pixels = np.asarray(quadro.resize((LADO, LADO), Image.Resampling.BILINEAR), "f4") / 255
    pixels = ((pixels - MEDIA) / DESVIO).transpose(2, 0, 1)[None]
    # uma foto por vez: cada análise já usa todos os núcleos
    with _trava:
        vetores, caixas = _abrir().run(SAIDAS, {"pixel_values": pixels})
    centro, tamanho = caixas[0, :, :2], caixas[0, :, 2:]
    return np.concatenate([centro - tamanho / 2, centro + tamanho / 2], 1) * lado, vetores[0]
