import * as THREE from "three";
import { Mundo, Sensor, prepararRenderizador, lugar, LUGARES, VISAO } from "./mundo.js";
import { Rastreador, explicar, NOMES } from "./rastreio.js";
import { comServidor, gravar } from "./historico.js";

const $ = (id) => document.getElementById(id);
const CORES = ["#ffffff", "#27a35a", "#f0a020", "#e8452a"];
const NASCE = -23;
const LINHA = 1.7;
const BRACO = 6.4;
const FIM = 17;
const CENARIOS = {
  Normal: { velocidade: 3, luz: 100, defeitos: 35 },
  "Esteira rápida": { velocidade: 9, luz: 100, defeitos: 35 },
  "Luz fraca": { velocidade: 3, luz: 14, defeitos: 35 },
  "Rápida no escuro": { velocidade: 11, luz: 8, defeitos: 35 },
};
const MODELOS = { normal: "Completo", mini: "Mini" };
const ajustes = { ...CENARIOS.Normal, modelo: "normal" };

/* fábrica */
const tela = $("linha");
const renderizador = prepararRenderizador(new THREE.WebGLRenderer({ canvas: tela, antialias: true }));
renderizador.setPixelRatio(Math.min(devicePixelRatio, 2));
const mundo = new Mundo();
const sensor = new Sensor(renderizador);
const visao = new THREE.PerspectiveCamera(26, 2, 1, 120);
visao.layers.enable(1);
mundo.cena.fog = null;

// o que só existe para quem visita: pórtico, câmera, braços e rampas
const extra = new THREE.Group();
const bloco = (material, ...medidas) => {
  const b = mundo.bloco(material, ...medidas);
  extra.add(b);
  return b;
};
const { metal, escuro } = mundo.materiais;
const amarelo = new THREE.MeshStandardMaterial({ color: "#f0b429", roughness: 0.5 });
const vermelho = new THREE.MeshStandardMaterial({ color: "#c42d10", roughness: 0.5 });
for (const z of [-2.7, 2.7]) bloco(escuro, 0, 1.2, z, 0.28, 8.2, 0.28);
bloco(escuro, 0, 5.3, 0, 0.32, 0.3, 5.7);
bloco(amarelo, 0, 4.85, 0, 0.9, 0.7, 0.8);
bloco(escuro, 0, 4.42, 0, 0.45, 0.2, 0.45);
const faixa = bloco(new THREE.MeshBasicMaterial({ color: "#ffffff" }), LINHA, 0.02, 0, 0.09, 0.02, 3.6);
faixa.castShadow = false;
const bracos = [-1, 1].map((lado) => {
  bloco(amarelo, BRACO, 0.7, lado * 3.1, 0.9, 1.5, 1);
  const g = new THREE.Group();
  g.add(mundo.bloco(metal, 0, 0.7, lado * 1.2, 0.3, 0.3, 2.4), mundo.bloco(escuro, 0, 0.7, 0, 2.6, 0.9, 0.16));
  g.position.set(BRACO, 0, lado * 2.45);
  extra.add(g);
  return { g, lado, empurra: 0 };
});
for (const lado of [-1, 1]) {
  // rampas por onde saem as caixas separadas
  const rampa = bloco(metal, BRACO + 1.6, -1.1, lado * 4.2, 4, 0.12, 4.6);
  rampa.rotation.x = lado * 0.45;
  bloco(lado > 0 ? vermelho : amarelo, BRACO + 1.6, -0.12, lado * 2.12, 4, 0.16, 0.2);
}
extra.traverse((o) => o.layers.set(1));
mundo.cena.add(extra);
const ALVOS = { rejeitada: 1, conferir: -1 };

function enquadrar() {
  const { clientWidth: l, clientHeight: a } = tela.parentElement;
  renderizador.setSize(l, a, false);
  visao.aspect = l / a;
  const estreita = visao.aspect < 1.4;
  visao.fov = estreita ? 34 : 22;
  visao.position.set(estreita ? 7 : 3, estreita ? 17 : 11.5, estreita ? 24 : 21);
  visao.lookAt(estreita ? 1.5 : 1.2, 0.5, 0.2);
  visao.updateProjectionMatrix();
}
new ResizeObserver(enquadrar).observe(tela.parentElement);
enquadrar();

/* estado */
let proximaCaixa = 0;
let relogio = 0;
let pausado = false;
let pronto = false;
let ocupado = false;
let ultimaFoto = null;
let foco = null;
const curva = [];
const placar = { total: 0, aprovada: 0, rejeitada: 0, conferir: 0, erros: 0 };
const rodadas = [];

const detector = new Worker(new URL("./detector.js", import.meta.url), { type: "module" });
const rastreador = new Rastreador({
  paraEsteira: (...p) => mundo.paraEsteira(...p), lugar, lugares: LUGARES, linha: LINHA,
  avisar(tipo, trilha, texto) {
    if (tipo === "decisao") decidir(trilha);
    else anotar(`Caixa ${trilha.numero}`, texto);
  },
});

function novosEstados() {
  const estados = Array(LUGARES).fill("garrafa");
  if (Math.random() * 100 < ajustes.defeitos) {
    const quantos = Math.random() < 0.7 ? 1 : 2;
    for (let i = 0; i < quantos; i++) estados[Math.floor(Math.random() * LUGARES)] = Math.random() < 0.5 ? "vazio" : "sem tampa";
  }
  return estados;
}

function anotar(quem, texto, erro) {
  const item = document.createElement("li");
  if (erro) item.className = "erro";
  const nome = document.createElement("span");
  nome.textContent = quem;
  item.append(nome, texto);
  $("eventos").prepend(item);
  while ($("eventos").children.length > 60) $("eventos").lastChild.remove();
}

function decidir(trilha) {
  // a caixa de verdade é a que está mais perto do lugar que o rastreador apontou
  const real = mundo.caixas
    .filter((c) => !c.veredito)
    .sort((a, b) => Math.abs(a.grupo.position.x - LINHA) - Math.abs(b.grupo.position.x - LINHA))[0];
  if (!real || Math.abs(real.grupo.position.x - LINHA) > 2.2) return;
  contar(real, trilha.veredito, trilha.numero);
}

function contar(real, veredito, numero) {
  const boa = real.estados.every((e) => e === "garrafa");
  const { situacao } = veredito;
  const acertou = situacao === (boa ? "aprovada" : "rejeitada");
  const errou = !acertou && situacao !== "conferir";
  real.veredito = situacao;
  placar.total++;
  placar[situacao]++;
  if (errou) placar.erros++;
  const rodada = rodadas[0];
  rodada.caixas++;
  if (acertou) rodada.acertos++;
  const texto = explicar(veredito);
  gravar({
    lugares: LUGARES, faltam: veredito.faltam, sem_tampa: veredito.semTampa, duvidas: veredito.duvidas,
    condicao: rodada.condicao, detector: rodada.modelo,
  }).then((aviso) => aviso && anotar("Histórico", aviso));
  etiquetar(real, texto, situacao, errou);
  const nome = numero ? `Caixa ${numero}` : "Sem leitura";
  if (errou) anotar(nome, boa ? `Erro: rejeitou uma caixa boa (${texto.toLowerCase()})` : "Erro: deixou passar uma caixa com defeito", true);
  else anotar(nome, `${{ aprovada: "Aprovada", rejeitada: "Rejeitada", conferir: "Separada para conferir" }[situacao]}. ${texto}.`);
  mostrarPlacar();
}

function etiquetar(caixa, texto, situacao, errou) {
  const e = document.createElement("p");
  e.className = `etiqueta ${situacao}${errou ? " errou" : ""}`;
  e.textContent = errou ? `${texto} (errou)` : texto;
  $("etiquetas").append(e);
  caixa.etiqueta = e;
}

function mostrarPlacar() {
  for (const k of ["total", "aprovada", "rejeitada", "conferir", "erros"]) $(`n-${k}`).textContent = placar[k];
  $("t-erros").textContent = placar.erros === 1 ? "erro" : "erros";
  $("rodadas").replaceChildren(...rodadas.map((r) => {
    const linha = document.createElement("tr");
    const taxa = r.caixas ? `${r.acertos} (${Math.round((100 * r.acertos) / r.caixas)}%)` : "–";
    for (const v of [r.condicao, r.modelo, r.caixas, taxa]) linha.insertCell().textContent = v;
    return linha;
  }));
}

function abrirRodada() {
  const pronta = Object.entries(CENARIOS).find(([, c]) => c.velocidade === ajustes.velocidade && c.luz === ajustes.luz);
  const condicao = pronta?.[0] ?? `Velocidade ${ajustes.velocidade}, luz ${ajustes.luz}%`;
  const modelo = MODELOS[ajustes.modelo];
  if (rodadas[0]?.condicao === condicao && rodadas[0].modelo === modelo) return;
  if (rodadas[0]?.caixas === 0) rodadas.shift();
  rodadas.unshift({ condicao, modelo, caixas: 0, acertos: 0 });
  rodadas.length = Math.min(rodadas.length, 8);
  mostrarPlacar();
}

/* movimento */
function mover(dt) {
  const passo = ajustes.velocidade * dt;
  mundo.lona.offset.x -= (passo / 48) * mundo.lona.repeat.x;
  proximaCaixa -= passo;
  if (proximaCaixa <= 0) {
    mundo.criarCaixa(NASCE, novosEstados());
    proximaCaixa = 4.5 + Math.random() * 1.5;
  }
  for (const b of bracos) {
    b.empurra = Math.max(0, b.empurra - dt * Math.max(1.6, ajustes.velocidade * 0.4));
    b.g.position.z = b.lado * (2.45 - 3.4 * Math.sin(Math.min(1, b.empurra) * Math.PI));
  }
  for (const c of [...mundo.caixas]) {
    const p = c.grupo.position;
    // passou da linha sem ninguém ver: o sistema não pode fingir que aprovou
    if (!c.veredito && p.x > LINHA + 2.2 && pronto) {
      contar(c, { situacao: "conferir", faltam: 0, semTampa: 0, duvidas: LUGARES }, null);
    }
    const lado = ALVOS[c.veredito];
    if (lado && !c.saindo && p.x >= BRACO - 0.3) {
      c.saindo = 0.001;
      bracos.find((b) => b.lado === -lado).empurra = 1;
    }
    if (c.saindo) {
      c.saindo += dt * Math.max(1, ajustes.velocidade * 0.3);
      p.z += lado * dt * Math.max(6, ajustes.velocidade * 2);
      p.x += passo * 0.3;
      if (Math.abs(p.z) > 3.4) {
        p.y -= dt * 9 * c.saindo;
        c.grupo.rotation.x += lado * dt * 1.2;
      }
    } else p.x += passo;
    if (p.x > FIM || p.y < -4) {
      c.etiqueta?.remove();
      mundo.remover(c);
    }
  }
}

const ponto = new THREE.Vector3();
function posicionarEtiquetas() {
  const { clientWidth: l, clientHeight: a } = tela;
  for (const c of mundo.caixas) {
    if (!c.etiqueta) continue;
    ponto.copy(c.grupo.position).setY(c.grupo.position.y + 2.9).project(visao);
    c.etiqueta.style.transform = `translate(${((ponto.x + 1) / 2) * l}px, ${((1 - ponto.y) / 2) * a}px) translate(-50%, -100%)`;
  }
}

/* câmera e detector */
function fotografar() {
  const luz = ajustes.luz / 100;
  // 1/60 s de exposição, a 40 pixels por unidade; no escuro a câmera precisa de mais tempo
  const borrao = (ajustes.velocidade * 40 * (luz < 0.3 ? 1.6 : 1)) / 60;
  const foto = sensor.fotografar(mundo, { luz, borrao, ruido: 1.5 });
  ultimaFoto = new ImageData(new Uint8ClampedArray(foto.data), foto.width, foto.height);
  const pixels = foto.data.slice();
  ocupado = true;
  detector.postMessage({ pixels, largura: foto.width, altura: foto.height, momento: relogio }, [pixels.buffer]);
}

detector.onmessage = ({ data }) => {
  if (data.erro) {
    console.error(data.erro);
    return avisar("O detector não abriu. Recarregue a página para tentar de novo.");
  }
  if (data.pronto) {
    pronto = true;
    ocupado = false;
    return avisar();
  }
  ocupado = false;
  rastreador.atualizar(data.objetos, data.momento, ajustes.velocidade);
  $("tempo").textContent = `${data.tempo.toFixed(0)} ms por quadro`;
  desenharCamera(data.objetos);
  acompanhar(data.momento);
};
detector.onerror = () => avisar("Este navegador não conseguiu abrir o detector.");

function avisar(texto) {
  $("aviso").textContent = texto ?? "";
  $("aviso").hidden = !texto;
}

const rascunho = Object.assign(document.createElement("canvas"), { width: VISAO.largura, height: VISAO.altura });
function desenharCamera(objetos) {
  const c = $("camera");
  const p = c.getContext("2d");
  const k = c.width / VISAO.largura;
  rascunho.getContext("2d").putImageData(ultimaFoto, 0, 0);
  p.drawImage(rascunho, 0, 0, c.width, c.height);
  const [x] = xDaLinha();
  p.fillStyle = "#fff";
  p.fillRect(x * k - 2, 0, 4, c.height);
  p.textBaseline = "top";
  for (const o of objetos) {
    const [x1, y1, x2, y2] = o.caixa.map((v) => v * k);
    p.strokeStyle = CORES[o.classe];
    p.lineWidth = o.classe ? 4 : 3;
    p.strokeRect(x1, y1, x2 - x1, y2 - y1);
    if (!o.classe) continue;
    p.fillStyle = CORES[o.classe];
    p.fillRect(x1, y1, 50, 26);
    p.fillStyle = o.classe === 2 ? "#0f172a" : "#fff";
    p.font = '700 22px "Barlow Condensed", sans-serif';
    p.fillText(`${Math.round(o.nota * 100)}%`, x1 + 6, y1 + 3);
  }
  p.font = '700 28px "Barlow Condensed", sans-serif';
  for (const t of rastreador.trilhas) {
    if (t.perdida > 2) continue;
    const [x1, , , y2] = t.caixa.map((v) => v * k);
    p.fillStyle = "#fff";
    p.fillRect(x1, y2 + 4, 104, 34);
    p.fillStyle = "#0f172a";
    p.fillText(`Caixa ${t.numero}`, x1 + 8, y2 + 8, 90);
  }
}
const xDaLinha = () => {
  ponto.set(LINHA, 0.55, 0).project(mundo.camera);
  return [((ponto.x + 1) / 2) * VISAO.largura];
};

function acompanhar(momento) {
  // a ficha segue a caixa que está mais perto de ser decidida
  const vivas = rastreador.trilhas.filter((t) => t.perdida < 3);
  foco = vivas.filter((t) => !t.veredito).sort((a, b) => b.x - a.x)[0] ?? vivas[0] ?? foco;
  const notas = [0, 0, 0, 0];
  if (foco && vivas.includes(foco)) {
    for (const l of foco.lugares) notas[l.ultima] = Math.max(notas[l.ultima], l.nota);
    $("ficha-titulo").textContent = `Caixa ${foco.numero}`;
    const parcial = foco.veredito ?? rastreador.julgar(foco);
    parcial.lugares.forEach((l, i) => {
      const li = $("lugares").children[i];
      li.dataset.classe = l.classe ?? "";
      li.firstChild.textContent = l.classe ? NOMES[l.classe] : "em dúvida";
      li.lastChild.textContent = l.classe && l.certeza ? `${Math.round(l.certeza * 100)}%` : "–";
    });
    $("ficha-texto").textContent = foco.veredito
      ? `${explicar(foco.veredito)}. Decidida com ${foco.quadros} quadros.`
      : `${foco.quadros} ${foco.quadros === 1 ? "quadro lido" : "quadros lidos"}. A decisão sai na linha branca.`;
  }
  curva.push({ momento, notas });
  while (curva.length && curva[0].momento < momento - 8) curva.shift();
  desenharCurva(momento);
}

function desenharCurva(agora) {
  const c = $("curva");
  const escala = Math.min(devicePixelRatio, 2);
  const [l, a] = [c.clientWidth, c.clientHeight];
  if (c.width !== Math.round(l * escala)) Object.assign(c, { width: Math.round(l * escala), height: Math.round(a * escala) });
  const p = c.getContext("2d");
  p.setTransform(escala, 0, 0, escala, 0, 0);
  p.clearRect(0, 0, l, a);
  const y = (v) => a - 18 - v * (a - 26);
  p.font = "12px Barlow, sans-serif";
  p.fillStyle = "#475569";
  p.strokeStyle = "#e2e8f0";
  for (const v of [0, 0.5, 1]) {
    p.fillText(`${v * 100}%`, 0, y(v) + 4);
    p.beginPath();
    p.moveTo(36, y(v));
    p.lineTo(l, y(v));
    p.stroke();
  }
  p.fillText("8 s atrás", 36, a - 2);
  p.textAlign = "right";
  p.fillText("agora", l, a - 2);
  p.textAlign = "left";
  p.lineWidth = 2;
  for (const classe of [1, 2, 3]) {
    p.strokeStyle = CORES[classe];
    p.beginPath();
    let solto = true;
    for (const { momento, notas } of curva) {
      if (!notas[classe]) {
        solto = true;
        continue;
      }
      const x = l - ((agora - momento) / 8) * (l - 36);
      if (solto) p.moveTo(x - 1, y(notas[classe]));
      p.lineTo(x, y(notas[classe]));
      solto = false;
    }
    p.stroke();
  }
}

/* controles */
$("lugares").replaceChildren(...Array.from({ length: LUGARES }, () => {
  const li = document.createElement("li");
  li.append(document.createElement("span"), document.createElement("b"));
  li.firstChild.textContent = "em dúvida";
  li.lastChild.textContent = "–";
  return li;
}));

const UNIDADES = { velocidade: (v) => `${(v * 0.1).toFixed(2).replace(".", ",")} m/s`, luz: (v) => `${v}%`, defeitos: (v) => `${v}%` };
function aplicar() {
  for (const k of Object.keys(UNIDADES)) {
    $(k).value = ajustes[k];
    $(`v-${k}`).textContent = UNIDADES[k](ajustes[k]);
  }
  for (const b of $("cenarios").children) {
    const c = CENARIOS[b.dataset.nome];
    b.setAttribute("aria-pressed", c.velocidade === ajustes.velocidade && c.luz === ajustes.luz);
  }
  for (const b of $("modelos").children) b.setAttribute("aria-pressed", b.dataset.nome === ajustes.modelo);
  // no quadro grande a luz só escurece a vista; a câmera recebe a conta exata
  tela.style.filter = `brightness(${0.28 + 0.72 * Math.sqrt(ajustes.luz / 100)})`;
  abrirRodada();
}
const botao = (onde, nome, texto, detalhe, aoClicar) => {
  const b = document.createElement("button");
  b.type = "button";
  b.dataset.nome = nome;
  b.append(texto);
  if (detalhe) b.append(Object.assign(document.createElement("small"), { textContent: detalhe }));
  b.addEventListener("click", aoClicar);
  $(onde).append(b);
};
for (const nome of Object.keys(CENARIOS)) botao("cenarios", nome, nome, "", () => aplicar(Object.assign(ajustes, CENARIOS[nome])));
const DETALHES = { normal: "292 KB", mini: "73 KB" };
for (const nome of Object.keys(MODELOS)) {
  botao("modelos", nome, MODELOS[nome], DETALHES[nome], () => {
    if (ajustes.modelo === nome) return;
    ajustes.modelo = nome;
    detector.postMessage({ modelo: nome });
    aplicar();
  });
}
for (const k of Object.keys(UNIDADES)) {
  $(k).addEventListener("input", (e) => {
    ajustes[k] = Number(e.target.value);
    aplicar();
  });
}
$("pausa").addEventListener("click", () => {
  pausado = !pausado;
  $("pausa").textContent = pausado ? "Continuar" : "Pausar";
  $("pausa").setAttribute("aria-pressed", pausado);
});

const raio = new THREE.Raycaster();
raio.layers.enable(1);
function garrafaEm(evento) {
  const r = tela.getBoundingClientRect();
  raio.setFromCamera(new THREE.Vector2(((evento.clientX - r.left) / r.width) * 2 - 1, 1 - ((evento.clientY - r.top) / r.height) * 2), visao);
  let melhor = null;
  // mede pela distância até o eixo da garrafa: um lugar vazio também pode ser tocado
  for (const c of mundo.caixas) {
    if (c.veredito) continue;
    for (const g of c.garrafas) {
      const base = g.getWorldPosition(new THREE.Vector3());
      const d = raio.ray.distanceSqToSegment(base, base.clone().setY(2.1));
      if (d < 0.22 && (!melhor || base.z > melhor.z)) melhor = { c, i: g.userData.lugar, z: base.z };
    }
  }
  return melhor;
}
const PROXIMO = { garrafa: "sem tampa", "sem tampa": "vazio", vazio: "garrafa" };
tela.addEventListener("click", (e) => {
  const alvo = garrafaEm(e);
  if (alvo) mundo.mudarLugar(alvo.c, alvo.i, PROXIMO[alvo.c.estados[alvo.i]]);
});
tela.addEventListener("pointermove", (e) => $("fabrica").classList.toggle("mira", !!garrafaEm(e)));

$("barra").hidden = !comServidor;

/* começa com a esteira já cheia */
for (let x = -4.5; x > NASCE; x -= 5) mundo.criarCaixa(x, novosEstados());
proximaCaixa = 3;
detector.postMessage({ modelo: ajustes.modelo });
aplicar();

let antes = performance.now();
renderizador.setAnimationLoop((agora) => {
  const dt = Math.min(0.1, (agora - antes) / 1000);
  antes = agora;
  if (!pausado && pronto) {
    relogio += dt;
    mover(dt);
    if (!ocupado) fotografar();
  }
  renderizador.render(mundo.cena, visao);
  posicionarEtiquetas();
});
