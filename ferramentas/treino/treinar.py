"""Treina o detector da esteira do zero, no processador, e exporta em ONNX.

Uso: python treinar.py FOTOS_TREINO FOTOS_PROVA --tamanho normal --passos 4000

A rede olha a imagem em 320x192 e responde, para cada quadradinho de 8 pixels,
se ali está o centro de uma caixa, garrafa, garrafa sem tampa ou lugar vazio.
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image

L, A, SALTO = 320, 192, 8
CLASSES = ["caixa", "garrafa", "sem tampa", "vazio"]
LARGURAS = {"normal": (16, 32, 64, 96), "mini": (8, 16, 24, 32)}


def conv(entra, sai, k=3, s=1, g=1):
    return nn.Sequential(nn.Conv2d(entra, sai, k, s, k // 2, groups=g, bias=False), nn.BatchNorm2d(sai), nn.ReLU6(True))


class Bloco(nn.Module):
    """Convolução separada em duas partes: faz quase o mesmo com bem menos conta."""

    def __init__(self, entra, sai, s=1):
        super().__init__()
        self.corpo = nn.Sequential(conv(entra, entra, 5, s, entra), nn.Conv2d(entra, sai, 1, bias=False), nn.BatchNorm2d(sai))
        self.soma = entra == sai and s == 1

    def forward(self, x):
        y = self.corpo(x)
        return F.relu6(x + y if self.soma else y)


class Detector(nn.Module):
    def __init__(self, larguras):
        super().__init__()
        a, b, c, d = larguras
        self.inicio = nn.Sequential(conv(3, a, 3, 2), Bloco(a, b, 2), Bloco(b, b), Bloco(b, c, 2), Bloco(c, c), Bloco(c, c))
        self.fundo = nn.Sequential(Bloco(c, d, 2), Bloco(d, d), Bloco(d, d), conv(d, c, 1))
        self.fim = nn.Sequential(Bloco(c, c), Bloco(c, c))
        self.classe = nn.Conv2d(c, len(CLASSES), 1)
        self.medida = nn.Conv2d(c, 8, 1)  # 4 distâncias para a caixa, 4 para os lugares
        nn.init.constant_(self.classe.bias, -4)

    def forward(self, x):
        x = self.inicio(x / 127.5 - 1)
        x = self.fim(x + F.interpolate(self.fundo(x), scale_factor=2.0, mode="nearest"))
        return torch.cat([self.classe(x).sigmoid(), self.medida(x)], 1)


def carregar(pasta):
    pasta = Path(pasta)
    respostas = json.loads((pasta / "respostas.json").read_text())
    fotos = np.stack([np.asarray(Image.open(pasta / r["foto"]).convert("RGB")) for r in respostas])
    alvos = [preparar(r["objetos"]) for r in respostas]
    mapas, medidas, pesos, ignorar = (np.stack(p) for p in zip(*alvos))
    return (torch.from_numpy(fotos), *map(torch.from_numpy, (mapas, medidas, pesos, ignorar))), respostas


def visivel(caixa):
    x1, y1, x2, y2 = caixa
    dentro = max(0, min(x2, L) - max(x1, 0)) * max(0, min(y2, A) - max(y1, 0))
    return dentro / ((x2 - x1) * (y2 - y1))


def preparar(objetos):
    h, w = A // SALTO, L // SALTO
    mapa = np.zeros((len(CLASSES), h, w), "f4")
    medida = np.zeros((8, h, w), "f4")
    peso = np.zeros((2, h, w), "f4")
    ignorar = np.zeros((len(CLASSES), h, w), "f4")
    gy, gx = np.mgrid[:h, :w]
    for o in objetos:
        k, caixa = o["classe"], np.array(o["caixa"])
        parte = visivel(caixa)
        if parte <= 0:
            continue
        cx, cy = (caixa[:2] + caixa[2:]) / 2 / SALTO - 0.5
        cobre = (np.abs(gx - cx) < 2) & (np.abs(gy - cy) < 2)
        if parte < 0.75:
            # cortado na borda da foto: não ensina nem que sim nem que não
            for c in [0] if k == 0 else [1, 2, 3]:
                ignorar[c][cobre] = 1
            continue
        ix, iy = int(round(cx)), int(round(cy))
        if not (0 <= ix < w and 0 <= iy < h):
            continue
        sigma = 1.2 if k == 0 else 0.7
        g = np.exp(-((gx - ix) ** 2 + (gy - iy) ** 2) / (2 * sigma**2)).astype("f4")
        mapa[k] = np.maximum(mapa[k], g)
        grupo = 0 if k == 0 else 1
        perto = (np.abs(gx - ix) <= 1) & (np.abs(gy - iy) <= 1) & (g > peso[grupo])
        centro_x, centro_y = (gx + 0.5) * SALTO, (gy + 0.5) * SALTO
        lados = np.stack([centro_x - caixa[0], centro_y - caixa[1], caixa[2] - centro_x, caixa[3] - centro_y]) / 32
        medida[grupo * 4 : grupo * 4 + 4][:, perto] = lados[:, perto]
        peso[grupo][perto] = g[perto]
    return mapa, medida, peso, ignorar


def perda(saida, mapa, medida, peso, ignorar):
    p = saida[:, :4].clamp(1e-5, 1 - 1e-5)
    certo = mapa > 0.999
    positivo = -((1 - p) ** 2 * p.log())[certo].sum()
    negativo = -((1 - mapa) ** 4 * p**2 * (1 - p).log() * (1 - ignorar))[~certo].sum()
    erro = F.smooth_l1_loss(saida[:, 4:], medida, reduction="none", beta=0.05)
    pesos = peso.repeat_interleave(4, 1)
    return (positivo + negativo) / certo.sum().clamp(min=1) + 2 * (erro * pesos).sum() / pesos.sum().clamp(min=1)


def ler_saida(saida, corte=0.4):
    """De mapa para lista de objetos: (classe, confiança, caixa)."""
    achados = []
    for classes, grupo in (([0], 0), ([1, 2, 3], 1)):
        notas = saida[classes]
        melhor = notas.max(0)
        qual = notas.argmax(0)
        borda = np.pad(melhor, 1)
        vizinhos = np.max([borda[1 + i : 1 + i + melhor.shape[0], 1 + j : 1 + j + melhor.shape[1]] for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)
        for y, x in zip(*np.where((melhor >= corte) & (melhor == vizinhos))):
            e, t, d, b = saida[4 + grupo * 4 : 8 + grupo * 4, y, x] * 32
            cx, cy = (x + 0.5) * SALTO, (y + 0.5) * SALTO
            achados.append((classes[qual[y, x]], float(melhor[y, x]), (cx - e, cy - t, cx + d, cy + b)))
    return achados


def iou(a, b):
    w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    comum = w * h
    return comum / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - comum)


def avaliar(prever, fotos, respostas):
    """Acerto por classe em fotos que a rede nunca viu, objeto por objeto."""
    certos, faltou, inventou = np.zeros(4, int), np.zeros(4, int), np.zeros(4, int)
    for foto, r in zip(fotos, respostas):
        achados = ler_saida(prever(foto))
        usados = set()
        for o in r["objetos"]:
            parte = visivel(o["caixa"])
            if parte <= 0:
                continue
            notas = [(iou(a[2], o["caixa"]), i) for i, a in enumerate(achados) if i not in usados and (a[0] == 0) == (o["classe"] == 0)]
            nota, i = max(notas, default=(0, -1))
            if nota > 0.4:
                usados.add(i)
                if parte >= 0.75:
                    if achados[i][0] == o["classe"]:
                        certos[o["classe"]] += 1
                    else:
                        faltou[o["classe"]] += 1
                        inventou[achados[i][0]] += 1
            elif parte >= 0.75:
                faltou[o["classe"]] += 1
        for i, a in enumerate(achados):
            if i not in usados:
                inventou[a[0]] += 1
    return {
        nome: {"achou": round(100 * c / max(1, c + f), 1), "acertou": round(100 * c / max(1, c + i), 1), "total": int(c + f)}
        for nome, c, f, i in zip(CLASSES, certos, faltou, inventou)
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("treino")
    ap.add_argument("prova")
    ap.add_argument("--tamanho", choices=LARGURAS, default="normal")
    ap.add_argument("--passos", type=int, default=4000)
    ap.add_argument("--lote", type=int, default=24)
    ap.add_argument("--saida", default=str(Path(__file__).resolve().parents[2] / "esteira/modelos"))
    op = ap.parse_args()
    torch.manual_seed(0)

    (fotos, *alvos), _ = carregar(op.treino)
    (fotos_prova, *_), respostas = carregar(op.prova)
    rede = Detector(LARGURAS[op.tamanho])
    print(f"{op.tamanho}: {sum(p.numel() for p in rede.parameters()):,} parâmetros, {len(fotos)} fotos", flush=True)
    otimo = torch.optim.AdamW(rede.parameters(), 3e-3, weight_decay=1e-4)
    ritmo = torch.optim.lr_scheduler.OneCycleLR(otimo, 4e-3, op.passos, pct_start=0.1)
    inicio, soma = time.time(), 0
    for passo in range(1, op.passos + 1):
        i = torch.randint(len(fotos), (op.lote,))
        x = fotos[i].permute(0, 3, 1, 2).float()
        # varia contraste e cor para não decorar um tom só
        x = (x - 128) * (0.8 + 0.4 * torch.rand(op.lote, 1, 1, 1)) + 128 + 16 * (torch.rand(op.lote, 3, 1, 1) - 0.5)
        custo = perda(rede(x.clamp(0, 255)), *(a[i] for a in alvos))
        otimo.zero_grad()
        custo.backward()
        nn.utils.clip_grad_norm_(rede.parameters(), 5)
        otimo.step()
        ritmo.step()
        soma += custo.item()
        if passo % 200 == 0:
            print(f"passo {passo}: perda {soma / 200:.3f}, {time.time() - inicio:.0f} s", flush=True)
            soma = 0

    rede.eval()
    arquivo = Path(op.saida) / f"{op.tamanho}.onnx"
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    torch.onnx.export(rede, torch.zeros(1, 3, A, L), str(arquivo), input_names=["foto"], output_names=["mapa"], opset_version=17, dynamo=False)

    import onnxruntime

    sessao = onnxruntime.InferenceSession(str(arquivo), providers=["CPUExecutionProvider"])
    medida = avaliar(lambda f: sessao.run(None, {"foto": f.permute(2, 0, 1)[None].float().numpy()})[0][0], fotos_prova, respostas)
    print(json.dumps(medida, ensure_ascii=False, indent=1))
    arquivo.with_suffix(".json").write_text(json.dumps(medida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
