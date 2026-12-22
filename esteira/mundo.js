// A fábrica: esteira, caixas, garrafas e as duas câmeras.
// O treino do detector e a página usam este mesmo arquivo.
import * as THREE from "three";

export const COLUNAS = 3;
export const LINHAS = 2;
export const LUGARES = COLUNAS * LINHAS;
export const PASSO = 1.05;
export const VISAO = { largura: 320, altura: 192 };
export const CLASSES = ["caixa", "garrafa", "sem tampa", "vazio"];
export const ESTADOS = ["garrafa", "sem tampa", "vazio"];

const ALTURA_CAIXA = 1.05;
const TOPO = 2.08;

function textura(largura, altura, desenhar, repetir) {
  const tela = document.createElement("canvas");
  tela.width = largura;
  tela.height = altura;
  desenhar(tela.getContext("2d"), largura, altura);
  const t = new THREE.CanvasTexture(tela);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  if (repetir) t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return t;
}

const plastico = (cor, brilho = 0.35) => new THREE.MeshStandardMaterial({ color: cor, roughness: brilho });

export class Mundo {
  constructor() {
    this.cena = new THREE.Scene();
    this.cena.background = new THREE.Color("#8d9a9c");
    this.caixas = [];
    this.materiais = {
      garrafa: plastico("#f4f2ea", 0.3),
      tampa: plastico("#1f5fae"),
      boca: plastico("#20262a", 0.7),
      caixa: plastico("#c8362f", 0.5),
      metal: new THREE.MeshStandardMaterial({ color: "#aeb8ba", roughness: 0.4, metalness: 0.5 }),
      escuro: plastico("#2a3236", 0.7),
    };
    this.rotulo = textura(512, 150, (p, l, a) => {
      p.fillStyle = "#fff";
      p.fillRect(0, 0, l, a);
      p.fillStyle = "#1f5fae";
      p.fillRect(0, a * 0.12, l, a * 0.76);
      p.fillStyle = "#fff";
      p.textAlign = "center";
      p.font = "800 66px sans-serif";
      for (const x of [l / 4, (3 * l) / 4]) p.fillText("LEITE", x, a * 0.66);
    });
    this.materiais.rotulo = new THREE.MeshStandardMaterial({ map: this.rotulo, roughness: 0.45 });
    this.#formas();
    this.#luzes();
    this.#esteira();
    this.camera = new THREE.PerspectiveCamera(25, VISAO.largura / VISAO.altura, 1, 40);
    this.mirar();
  }

  mirar(dx = 0, dy = 0, dz = 0) {
    this.camera.position.set(dx, 12.4 + dy, 4.1 + dz);
    this.camera.lookAt(0, 0.9, 0);
    this.camera.updateMatrixWorld();
  }

  #formas() {
    const v = (x, y) => new THREE.Vector2(x, y);
    const curva = new THREE.SplineCurve([v(0.45, 1.25), v(0.42, 1.42), v(0.3, 1.66), v(0.2, 1.8), v(0.18, 1.93)]).getPoints(12);
    this.formas = {
      corpo: new THREE.LatheGeometry([v(0, 0), v(0.42, 0), v(0.45, 0.05), ...curva], 28),
      faixa: new THREE.CylinderGeometry(0.456, 0.456, 0.6, 28, 1, true),
      tampa: new THREE.CylinderGeometry(0.215, 0.225, 0.2, 22),
      boca: new THREE.CylinderGeometry(0.15, 0.15, 0.02, 20),
      bloco: new THREE.BoxGeometry(1, 1, 1),
    };
  }

  #luzes() {
    this.ceu = new THREE.HemisphereLight("#ffffff", "#7f8a86", 1.6);
    this.sol = new THREE.DirectionalLight("#fff4e4", 2.4);
    this.sol.position.set(-4, 12, 5);
    this.sol.castShadow = true;
    this.sol.shadow.mapSize.set(1024, 1024);
    Object.assign(this.sol.shadow.camera, { left: -14, right: 14, top: 9, bottom: -9, near: 1, far: 30 });
    this.sol.shadow.normalBias = 0.05;
    this.cena.add(this.ceu, this.sol, this.sol.target);
  }

  #esteira() {
    this.lona = textura(256, 256, (p, l, a) => {
      p.fillStyle = "#3a4347";
      p.fillRect(0, 0, l, a);
      p.fillStyle = "#333b3f";
      for (let i = 0; i < 4; i++) p.fillRect((i * l) / 4, 0, 5, a);
      for (let i = 0; i < 500; i++) {
        p.fillStyle = `rgb(255 255 255 / ${Math.random() * 0.05})`;
        p.fillRect(Math.random() * l, Math.random() * a, 3, 2);
      }
    }, true);
    this.lona.repeat.set(16, 1);
    this.materiais.lona = new THREE.MeshStandardMaterial({ map: this.lona, roughness: 0.85 });
    const chao = new THREE.Mesh(new THREE.PlaneGeometry(260, 220), plastico("#97a3a3", 0.9));
    chao.rotation.x = -Math.PI / 2;
    chao.position.y = -3;
    this.chao = chao;
    const lona = this.bloco(this.materiais.lona, 0, -0.1, 0, 48, 0.2, 3.6);
    this.cena.add(chao, lona);
    for (const z of [-1.95, 1.95]) this.cena.add(this.bloco(this.materiais.metal, 0, -0.12, z, 48, 0.42, 0.26));
    for (let x = -20; x <= 20; x += 5) for (const z of [-1.7, 1.7]) this.cena.add(this.bloco(this.materiais.escuro, x, -1.7, z, 0.25, 2.8, 0.25));
    for (const objeto of [chao, lona]) objeto.receiveShadow = true;
  }

  bloco(material, x, y, z, sx, sy, sz) {
    const m = new THREE.Mesh(this.formas.bloco, material);
    m.position.set(x, y, z);
    m.scale.set(sx, sy, sz);
    m.castShadow = m.receiveShadow = true;
    return m;
  }

  #garrafa() {
    const g = new THREE.Group();
    const corpo = new THREE.Mesh(this.formas.corpo, this.materiais.garrafa);
    const faixa = new THREE.Mesh(this.formas.faixa, this.materiais.rotulo);
    faixa.position.y = 0.88;
    const tampa = new THREE.Mesh(this.formas.tampa, this.materiais.tampa);
    tampa.position.y = 1.98;
    const boca = new THREE.Mesh(this.formas.boca, this.materiais.boca);
    boca.position.y = 1.925;
    g.add(corpo, faixa, tampa, boca);
    g.userData = { tampa, boca };
    for (const m of [corpo, faixa, tampa]) m.castShadow = m.receiveShadow = true;
    return g;
  }

  criarCaixa(x, estados, acaso = Math.random) {
    const grupo = new THREE.Group();
    const m = this.materiais.caixa;
    const l = COLUNAS * PASSO + 0.14;
    const p = LINHAS * PASSO + 0.14;
    const h = ALTURA_CAIXA;
    const peca = (...medidas) => grupo.add(this.bloco(m, ...medidas));
    peca(0, 0.05, 0, l, 0.1, p);
    for (const lado of [-1, 1]) {
      for (const [y, a] of [[h * 0.22, h * 0.36], [h * 0.84, h * 0.3]]) {
        peca(0, y, (lado * p) / 2, l + 0.1, a, 0.1);
        peca((lado * l) / 2, y, 0, 0.1, a, p + 0.1);
      }
      for (let i = 0; i <= COLUNAS; i++) peca((i - COLUNAS / 2) * PASSO, h / 2, (lado * p) / 2, 0.12, h * 0.96, 0.12);
    }
    for (let i = 1; i < COLUNAS; i++) peca((i - COLUNAS / 2) * PASSO, h * 0.3, 0, 0.05, h * 0.55, p);
    peca(0, h * 0.3, 0, l, h * 0.55, 0.05);

    const garrafas = [];
    for (let i = 0; i < LUGARES; i++) {
      const g = this.#garrafa();
      const [cx, cz] = lugar(i);
      g.position.set(cx + (acaso() - 0.5) * 0.06, 0.1, cz + (acaso() - 0.5) * 0.06);
      g.rotation.y = acaso() * 6.28;
      g.userData.lugar = i;
      garrafas.push(g);
      grupo.add(g);
    }
    grupo.position.set(x, 0, (acaso() - 0.5) * 0.35);
    grupo.rotation.y = (acaso() - 0.5) * 0.14;
    const caixa = { grupo, garrafas, estados: [...estados] };
    grupo.userData.caixa = caixa;
    estados.forEach((e, i) => this.mudarLugar(caixa, i, e));
    this.cena.add(grupo);
    this.caixas.push(caixa);
    return caixa;
  }

  mudarLugar(caixa, i, estado) {
    caixa.estados[i] = estado;
    const g = caixa.garrafas[i];
    g.visible = estado !== "vazio";
    g.userData.tampa.visible = estado === "garrafa";
    g.userData.boca.visible = estado === "sem tampa";
  }

  remover(caixa) {
    this.cena.remove(caixa.grupo);
    this.caixas.splice(this.caixas.indexOf(caixa), 1);
  }

  // Calibração da câmera: leva um ponto da imagem para a esteira, na altura h.
  // Numa linha de verdade isso sai de quatro marcas medidas no chão.
  paraEsteira(px, py, h) {
    const p = new THREE.Vector3((px / VISAO.largura) * 2 - 1, 1 - (py / VISAO.altura) * 2, 0.5).unproject(this.camera);
    const o = this.camera.position;
    const t = (h - o.y) / (p.y - o.y);
    return [o.x + (p.x - o.x) * t, o.z + (p.z - o.z) * t];
  }

  // Respostas certas da imagem: usadas no treino e para conferir os acertos na página.
  gabarito() {
    const saida = [];
    const { largura, altura } = VISAO;
    const ponto = new THREE.Vector3();
    const medir = (grupo, x1, x2, y1, y2, z1, z2) => {
      let caixa = [Infinity, Infinity, -Infinity, -Infinity];
      for (const x of [x1, x2]) for (const y of [y1, y2]) for (const z of [z1, z2]) {
        ponto.set(x, y, z);
        grupo.localToWorld(ponto).project(this.camera);
        const px = ((ponto.x + 1) / 2) * largura;
        const py = ((1 - ponto.y) / 2) * altura;
        caixa = [Math.min(caixa[0], px), Math.min(caixa[1], py), Math.max(caixa[2], px), Math.max(caixa[3], py)];
      }
      return caixa;
    };
    for (const caixa of this.caixas) {
      caixa.grupo.updateMatrixWorld(true);
      const l = (COLUNAS * PASSO) / 2 + 0.12;
      const p = (LINHAS * PASSO) / 2 + 0.12;
      saida.push({ classe: 0, caixa: medir(caixa.grupo, -l, l, 0, 1.1, -p, p) });
      caixa.estados.forEach((estado, i) => {
        const [x, z] = lugar(i);
        // sempre o mesmo volume em volta do gargalo, haja garrafa ou não
        saida.push({ classe: CLASSES.indexOf(estado), caixa: medir(caixa.grupo, x - 0.4, x + 0.4, 1.35, TOPO, z - 0.4, z + 0.4) });
      });
    }
    return saida;
  }
}

export function lugar(i) {
  return [((i % COLUNAS) - (COLUNAS - 1) / 2) * PASSO, (Math.floor(i / COLUNAS) - (LINHAS - 1) / 2) * PASSO];
}

// O que a câmera entrega: pouca luz traz ruído e esteira rápida traz borrão.
export class Sensor {
  constructor(renderizador) {
    this.renderizador = renderizador;
    this.alvo = new THREE.WebGLRenderTarget(VISAO.largura, VISAO.altura, { samples: 4, colorSpace: THREE.SRGBColorSpace });
    this.bruto = new Uint8Array(VISAO.largura * VISAO.altura * 4);
    this.imagem = new ImageData(VISAO.largura, VISAO.altura);
  }

  fotografar(mundo, { luz = 1, borrao = 0, ruido = 0 } = {}) {
    const { largura: l, altura: a } = VISAO;
    this.renderizador.setRenderTarget(this.alvo);
    this.renderizador.render(mundo.cena, mundo.camera);
    this.renderizador.readRenderTargetPixels(this.alvo, 0, 0, l, a, this.bruto);
    this.renderizador.setRenderTarget(null);
    const { bruto } = this;
    const saida = this.imagem.data;
    const passos = Math.max(0, Math.round(borrao));
    const forca = ruido + (1 - Math.min(1, luz)) * 14;
    for (let y = 0; y < a; y++) {
      const linha = (a - 1 - y) * l;
      for (let x = 0; x < l; x++) {
        const k = (y * l + x) * 4;
        const n = forca ? (Math.random() + Math.random() + Math.random() - 1.5) * forca : 0;
        for (let c = 0; c < 3; c++) {
          let soma = 0;
          for (let d = 0; d <= passos; d++) soma += bruto[(linha + Math.min(l - 1, Math.max(0, x + d - (passos >> 1)))) * 4 + c];
          saida[k + c] = (soma / (passos + 1)) * luz + n;
        }
        saida[k + 3] = 255;
      }
    }
    return this.imagem;
  }
}

export function prepararRenderizador(renderizador) {
  renderizador.shadowMap.enabled = true;
  renderizador.shadowMap.type = THREE.PCFShadowMap;
  renderizador.toneMapping = THREE.NoToneMapping;
  return renderizador;
}
