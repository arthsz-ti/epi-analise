# Falta um?

Abra a foto de uma caixa e o sistema conta os itens, compara com o que deveria ter e mostra **onde** está o lugar vazio.

![Caixa de leite com 5 de 6 garrafas e o lugar vazio marcado em vermelho](docs/leite.png)

Não precisa treinar nada para cada produto: ele procura na foto a coisa que se repete. Serve para garrafa, lata, ovo ou cupcake. Se contar a coisa errada, toque no item certo.

![Forma com 4 de 6 cupcakes](docs/cupcakes.png)

Tudo roda no próprio computador, sem placa de vídeo, sem chave de API e sem custo. A foto não é guardada: o [histórico](#histórico) fica só com o resultado.

## Rodar

Precisa de Python 3.11 ou mais novo.

```bash
python -m venv .venv
.venv\Scripts\activate          # no Linux ou Mac: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate         # cria o arquivo do histórico
python manage.py runserver
```

Abra http://127.0.0.1:8000. Os exemplos já funcionam. Para analisar as suas fotos, baixe o modelo uma vez (155 MB):

```bash
python manage.py baixar_modelo
```

Cada foto nova leva uns 6 segundos em um processador de 4 núcleos. Depois disso, mudar a quantidade ou tocar em outro item responde na hora.

## Histórico

Cada foto e cada caixa da esteira vira uma linha em http://127.0.0.1:8000/historico, com totais, filtros e os motivos de rejeição.

![Histórico com totais, lista de caixas e motivos de rejeição](docs/historico.png)

- Corrigir a contagem de uma foto muda a linha dela, sem criar outra. As fotos de exemplo não entram.
- Se o banco cair, a conferência continua. Só o registro daquela caixa se perde.
- Para ver o painel cheio, rode `python manage.py historico_demo`. Para tirar as caixas inventadas, use `--apagar`.

### Trocar o banco

Sem configurar nada, o histórico fica em `historico.sqlite3`. Para usar PostgreSQL:

```bash
pip install "psycopg[binary]"
export DATABASE_URL=postgres://usuario:senha@servidor:5432/falta_um    # no Windows: set DATABASE_URL=...
python manage.py migrate
```

Nenhum código muda, e os testes rodam nos dois bancos a cada envio. Os registros antigos não vão junto sozinhos: use `dumpdata historico` antes de trocar e `loaddata` depois. Todo acesso ao banco passa por `historico/repositorio.py`.

### Antes de colocar na internet

O painel não tem login. Por isso, quando `SECRET_KEY` está definida, o histórico fica desligado: nada é gravado e a página não abre. Coloque um login na frente antes de ligar com `HISTORICO=1`. O que já foi conferido está em [docs/SEGURANCA.md](docs/SEGURANCA.md).

## Na esteira de produção

O segundo modo é uma linha inteira simulada em 3D. Uma câmera olha de cima, um detector acha caixas, garrafas, garrafas sem tampa e lugares vazios, e a caixa com defeito é empurrada para fora.

![Esteira com caixas de leite, imagem da câmera e placar](docs/esteira.png)

Com o servidor ligado, abra http://127.0.0.1:8000/static/esteira/index.html. Ele também roda sem Python nenhum por trás, só como página:

```bash
python -m http.server -d esteira
```

Tire tampas e garrafas com um toque, apague a luz, acelere a esteira e troque de detector. O detector roda no seu navegador, sem servidor.

### Como decide

1. **Detectar.** Uma rede pequena, treinada do zero para este projeto, lê cada quadro em 320x192. A completa tem 69 mil parâmetros (292 KB) e a mini tem 14 mil (73 KB).
2. **Rastrear.** Cada caixa ganha um número e é seguida de quadro em quadro, mesmo se sumir por alguns.
3. **Votar.** Cada quadro dá um voto por lugar da caixa, com peso pela confiança.
4. **Decidir na linha branca.** Aprovada, rejeitada ou, se os votos não bastam, separada para uma pessoa conferir.

### Quanto acerta

120 caixas novas em cada linha, metade com defeito, em média. O gabarito vem da própria simulação.

| Condição | Detector | Decisões certas | Para conferir | Defeito aprovado | Boa rejeitada |
| --- | --- | --- | --- | --- | --- |
| Normal | completo | 120 | 0 | 0 | 0 |
| Normal | mini | 120 | 0 | 0 | 0 |
| Esteira rápida | completo | 120 | 0 | 0 | 0 |
| Esteira rápida | mini | 120 | 0 | 0 | 0 |
| Luz fraca | completo | 120 | 0 | 0 | 0 |
| Luz fraca | mini | 120 | 0 | 0 | 0 |
| Rápida no escuro | completo | 119 | 1 | 0 | 0 |
| Rápida no escuro | mini | 115 | 5 | 0 | 0 |

Decidindo com uma foto só, sem rastreio, a condição rápida no escuro deixou passar caixas com defeito: 2 com o detector completo e 3 com o mini. As caixas sorteadas não são as mesmas nos dois casos, e a diferença é pequena para 120 caixas.

**O limite desses números:** o treino e o teste vêm do mesmo simulador. Eles mostram que o sistema funciona de ponta a ponta, não que acertaria tudo numa fábrica. Para uma linha real, seria preciso fotografar a linha e treinar de novo com essas fotos.

### Treinar e medir de novo

Precisa de Node, e de PyTorch e ONNX só para treinar.

```bash
cd ferramentas/treino && npm install && npx playwright install chromium
node gerar.js fotos 7000
node gerar.js prova 600
python treinar.py fotos prova --tamanho normal --passos 2500
node medir.js 120
```

## Usar pela API

```bash
curl -F foto=@caixa.jpg -F esperado=6 http://127.0.0.1:8000/api/fotos
```

```json
{
  "codigo": "9Z_IL4O2SyM1vIncLioDiw",
  "largura": 1200,
  "altura": 900,
  "resultado": {
    "encontrados": 5,
    "esperado": 6,
    "situacao": "falta",
    "linhas": 2,
    "colunas": 3,
    "itens": [[683.9, 165.8, 867.9, 416.5]],
    "vazios": [[430.1, 380.2, 610.4, 640.0]]
  },
  "no_historico": true
}
```

As listas `itens` e `vazios` foram encurtadas aqui; elas trazem uma caixa por item e por lugar vazio.

| Pedido | Campos | Para quê |
| --- | --- | --- |
| `POST /api/fotos` | `foto`, e se quiser `esperado`, `x`, `y` | Analisa uma foto nova |
| `POST /api/fotos/{codigo}/conferencia` | JSON com `esperado`, `x`, `y` | Confere de novo sem reenviar |
| `POST /api/decisoes` | JSON com `lugares`, `faltam`, `sem_tampa`, `duvidas`, e se quiser `condicao`, `detector` | Grava uma caixa conferida pela esteira |
| `GET /api/historico` | `periodo` (`hoje`, `7`, `30`, `tudo`), `origem`, `situacao`, `pagina` | Lê totais, motivos e a lista |

`x` e `y` dizem qual item contar, em pixels. Sem `esperado`, a quantidade é deduzida das linhas e colunas. As caixas vêm como `x1, y1, x2, y2`. O `codigo` vale por uma hora.

## Como funciona

1. **Ver.** O [OWLv2](https://huggingface.co/google/owlv2-base-patch16-ensemble), do Google, dá 3.600 palpites de caixa por foto. Só a metade que olha a imagem é usada, em ONNX.
2. **Agrupar.** Palpites que concordam viram um objeto. Quanto mais concordam, mais certeza.
3. **Achar os iguais.** Os objetos são comparados pela aparência, descontando a média da foto. O corte fica onde a semelhança cai de repente.
4. **Montar a grade.** Linhas e colunas são descobertas de vizinho em vizinho e ajustadas por homografia, o que funciona em foto tirada de lado. Célula sem item é lugar vazio.

O código está em `visao/` (motor, sem Django), `web/` (página e API), `historico/` (banco e painel) e `esteira/` (linha de produção).

## Quanto acerta

| Teste | Resultado |
| --- | --- |
| 20 caixas em 3D que não foram usadas no ajuste, com 0 a 2 itens faltando | 19 com a contagem e o número de lugares vazios certos |
| 48 fotos reais variadas do Open Images, que não foram usadas no ajuste | contagem exata em 33%, erro de até 1 em 46% |

A segunda linha é o limite honesto: são fotos de internet com itens empilhados, cortados ou misturados. O sistema foi feito para caixa, cartela e bandeja, com a foto pegando tudo e tirada de cima.

Para repetir a primeira medição (precisa de Node):

```bash
cd ferramentas/cena && npm install && npx playwright install chromium && npm run medicao
cd ../.. && python manage.py medir
```

Quando erra, costuma ser por contar um encaixe vazio como se fosse item, em caixa vista bem de cima.

## Testes

```bash
python manage.py test
node --test testes/*.test.mjs
```

## Créditos

- Modelo: OWLv2, Google, licença Apache 2.0, na [versão ONNX](https://huggingface.co/onnx-community/owlv2-base-patch16-ensemble-ONNX) da onnx-community.
- Fotos: [cupcakes](https://www.flickr.com/photos/johnjack/4264107233) de Random McRandomhead (recortada), [ovos](https://www.flickr.com/photos/blue_velcro/5825603533) de blue velcro e [bagels](https://www.flickr.com/photos/88526923@N00/1317485198) de benstein, todas [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/). As de leite e latas foram geradas em 3D para este projeto.
- Esteira: [three.js](https://threejs.org) e [ONNX Runtime Web](https://onnxruntime.ai), licença MIT. A ideia de comparar detectores ao vivo numa cena 3D veio do [SceneBench](https://github.com/admineral/SceneBench); o código, o detector e as imagens daqui são próprios.
- Fonte: Barlow, licença OFL.

---

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="esteira/assinatura-clara.svg">
  <img src="esteira/assinatura.svg" alt="Arthur S." height="36">
</picture>

Feito por [Arthur Saraiva](https://github.com/arthsz-ti)
