const $ = (id) => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";
const quadro = $("quadro");
const imagem = $("imagem");
const marcas = $("marcas");
const ficha = document.querySelector(".ficha");
const botoes = [...document.querySelectorAll("[data-codigo]")];

let codigo = null;
let clique = null;
let pedidoAtual = 0;
let enderecoLocal = null;

const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;

function avisar(texto) {
  $("aviso").textContent = texto ?? "";
  $("aviso").hidden = !texto;
}

function criar(nome, atributos, texto) {
  const no = document.createElementNS(NS, nome);
  for (const [chave, valor] of Object.entries(atributos)) no.setAttribute(chave, valor);
  if (texto !== undefined) no.textContent = texto;
  marcas.append(no);
  return no;
}

function retangulo([x1, y1, x2, y2], classe, atraso) {
  const no = criar("rect", { x: x1, y: y1, width: x2 - x1, height: y2 - y1, rx: 6, class: `${classe} surge` });
  no.style.animationDelay = `${atraso}ms`;
}

function desenhar({ largura, altura, resultado }) {
  marcas.replaceChildren();
  marcas.setAttribute("viewBox", `0 0 ${largura} ${altura}`);
  if (!resultado) return;
  const espera = Math.min(70, 1000 / resultado.itens.length);
  const lados = resultado.itens.map(([x1, y1, x2, y2]) => Math.min(x2 - x1, y2 - y1)).sort((a, b) => a - b);
  const raio = Math.min(Math.max(lados[lados.length >> 1] * 0.17, largura / 110), largura / 45);
  resultado.itens.forEach((caixa, i) => {
    retangulo(caixa, "item", i * espera);
    const x = caixa[0] + raio;
    const y = caixa[1] + raio;
    for (const no of [
      criar("circle", { cx: x, cy: y, r: raio, class: "bolinha surge" }),
      criar("text", { x, y, class: "numero surge", "font-size": raio * 1.35 }, i + 1),
    ]) {
      if (no.nodeName === "text") no.style.fontSize = `${raio * 1.35}px`;
      no.style.animationDelay = `${i * espera}ms`;
    }
  });
  for (const caixa of resultado.vazios) retangulo(caixa, "vazio", resultado.itens.length * espera + 120);
}

function mostrar(dados) {
  desenhar(dados);
  const r = dados.resultado;
  if (!r) {
    ficha.dataset.situacao = "";
    $("encontrados").textContent = $("total").textContent = "–";
    $("veredito").textContent = "Nada para contar";
    $("detalhe").textContent = clique ? "Não achei um item nesse ponto. Toque bem no meio dele." : "Não achei itens repetidos nesta foto.";
    return;
  }
  const diferenca = Math.abs(r.encontrados - r.esperado);
  ficha.dataset.situacao = r.situacao;
  $("encontrados").textContent = r.encontrados;
  $("total").textContent = r.esperado;
  document.querySelector(".contagem").classList.toggle("longa", `${r.encontrados}${r.esperado}`.length > 3);
  $("esperado").value = r.esperado;
  $("veredito").textContent = {
    completa: "Completa",
    falta: `${diferenca === 1 ? "Falta" : "Faltam"} ${diferenca}`,
    sobra: `${diferenca === 1 ? "Sobra" : "Sobram"} ${diferenca}`,
  }[r.situacao];
  const partes = [];
  if (r.linhas) partes.push(`Arrumação de ${plural(r.linhas, "linha", "linhas")} por ${plural(r.colunas, "coluna", "colunas")}.`);
  if (r.vazios.length) partes.push(r.vazios.length === 1 ? "O lugar vazio está em vermelho." : "Os lugares vazios estão em vermelho.");
  else if (r.situacao === "falta") partes.push("Não dá para dizer em que lugar.");
  $("detalhe").textContent = partes.join(" ");
}

async function pedir(endereco, opcoes) {
  const numero = ++pedidoAtual;
  quadro.classList.add("ocupado");
  let dados;
  let problema;
  try {
    const resposta = await fetch(endereco, { method: "POST", ...opcoes });
    dados = await resposta.json();
    if (!resposta.ok) problema = dados.erro;
  } catch {
    problema = "Não consegui falar com o sistema. Confira se ele está rodando.";
  }
  if (numero !== pedidoAtual) return;
  quadro.classList.remove("ocupado");
  avisar(problema);
  if (problema) {
    if (!codigo) $("veredito").textContent = "Não deu para contar";
    return;
  }
  codigo = dados.codigo;
  mostrar(dados);
}

function conferir(esperado) {
  if (!codigo) return;
  const corpo = { ...clique, ...(esperado ? { esperado } : {}) };
  pedir(`/api/fotos/${encodeURIComponent(codigo)}/conferencia`, {
    body: JSON.stringify(corpo),
    headers: { "content-type": "application/json" },
  });
}

const numeroFixo = () => ($("manter").checked ? Number($("esperado").value) || null : null);

function trocarFoto(endereco, credito = "", link = "") {
  codigo = clique = null;
  marcas.replaceChildren();
  avisar();
  ficha.dataset.situacao = "";
  $("encontrados").textContent = $("total").textContent = "–";
  $("veredito").textContent = "Contando";
  $("detalhe").textContent = "";
  imagem.src = endereco;
  $("credito").replaceChildren();
  if (link) {
    const a = document.createElement("a");
    a.href = link;
    a.rel = "noopener";
    a.textContent = credito;
    $("credito").append(a);
  } else $("credito").textContent = credito;
}

function abrirExemplo(botao) {
  for (const b of botoes) b.setAttribute("aria-pressed", b === botao);
  trocarFoto(botao.dataset.imagem, botao.dataset.credito, botao.dataset.link);
  imagem.alt = botao.innerText.trim();
  codigo = botao.dataset.codigo;
  conferir(numeroFixo() ?? Number(botao.dataset.esperado));
}

async function enviar(arquivo) {
  if (!arquivo) return;
  for (const b of botoes) b.setAttribute("aria-pressed", false);
  if (enderecoLocal) URL.revokeObjectURL(enderecoLocal);
  enderecoLocal = URL.createObjectURL(arquivo);
  trocarFoto(enderecoLocal);
  imagem.alt = "Sua foto";
  avisar("Analisando a foto. Leva alguns segundos.");
  const corpo = new FormData();
  corpo.append("foto", arquivo);
  if (numeroFixo()) corpo.append("esperado", numeroFixo());
  await pedir("/api/fotos", { body: corpo });
}

marcas.addEventListener("click", (evento) => {
  if (!codigo) return;
  const ponto = new DOMPoint(evento.clientX, evento.clientY).matrixTransform(marcas.getScreenCTM().inverse());
  const { width, height } = marcas.viewBox.baseVal;
  if (ponto.x < 0 || ponto.y < 0 || ponto.x > width || ponto.y > height) return;
  clique = { x: ponto.x, y: ponto.y };
  conferir(numeroFixo());
});

for (const b of botoes) b.addEventListener("click", () => abrirExemplo(b));
$("arquivo").addEventListener("change", (e) => {
  enviar(e.target.files[0]);
  e.target.value = "";
});
$("esperado").addEventListener("change", (e) => {
  const n = Math.min(999, Math.max(1, Math.round(Number(e.target.value)) || 1));
  e.target.value = n;
  conferir(n);
});
for (const [id, passo] of [["menos", -1], ["mais", 1]]) {
  $(id).addEventListener("click", () => {
    $("esperado").value = Math.min(999, Math.max(1, Number($("esperado").value) + passo));
    conferir(Number($("esperado").value));
  });
}
for (const tipo of ["dragenter", "dragover", "dragleave", "drop"]) {
  quadro.addEventListener(tipo, (evento) => {
    evento.preventDefault();
    quadro.classList.toggle("arrastando", tipo === "dragenter" || tipo === "dragover");
    if (tipo === "drop") enviar(evento.dataTransfer.files[0]);
  });
}

if (botoes.length) abrirExemplo(botoes[0]);
