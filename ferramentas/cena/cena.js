import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

const LARGURA = 1200;
const ALTURA = 900;
const renderizador = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderizador.setSize(LARGURA, ALTURA);
renderizador.shadowMap.enabled = true;
renderizador.shadowMap.type = THREE.PCFSoftShadowMap;
renderizador.toneMapping = THREE.ACESFilmicToneMapping;
document.body.append(renderizador.domElement);
const ambiente = new THREE.PMREMGenerator(renderizador).fromScene(new RoomEnvironment(), 0.04).texture;

function sorteador(semente) {
  let s = semente >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function textura(largura, altura, desenhar) {
  const tela = document.createElement("canvas");
  tela.width = largura;
  tela.height = altura;
  desenhar(tela.getContext("2d"), largura, altura);
  const t = new THREE.CanvasTexture(tela);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

const madeira = (acaso, tom) =>
  textura(1024, 1024, (p, l, a) => {
    for (let tabua = 0; tabua < 6; tabua++) {
      const y = (tabua * a) / 6;
      p.fillStyle = `hsl(${tom} ${26 + acaso() * 8}% ${50 + acaso() * 8}%)`;
      p.fillRect(0, y, l, a / 6);
      for (let i = 0; i < 70; i++) {
        p.strokeStyle = `hsla(${tom - 4} 35% 28% / ${0.04 + acaso() * 0.1})`;
        p.beginPath();
        const v = y + (acaso() * a) / 6;
        p.moveTo(0, v);
        p.bezierCurveTo(l / 3, v + acaso() * 8 - 4, (2 * l) / 3, v + acaso() * 8 - 4, l, v);
        p.stroke();
      }
      p.fillStyle = "rgba(40,25,15,.55)";
      p.fillRect(0, y, l, 3);
    }
  });

function garrafaDeLeite(acaso) {
  const rotulo = textura(1024, 300, (p, l, a) => {
    p.fillStyle = "#1f5fae";
    p.fillRect(0, 0, l, a);
    p.fillStyle = "#fff";
    p.textAlign = "center";
    for (const x of [l / 4, (3 * l) / 4]) {
      p.font = "800 120px sans-serif";
      p.fillText("LEITE", x, a * 0.52);
      p.font = "600 56px sans-serif";
      p.fillText("integral 1 L", x, a * 0.8);
    }
  });
  const plastico = new THREE.MeshPhysicalMaterial({ color: "#f7f5ee", roughness: 0.32, clearcoat: 0.3 });
  const azul = new THREE.MeshPhysicalMaterial({ color: "#1f5fae", roughness: 0.35 });
  const perfil = [[0, 0], [0.42, 0], [0.45, 0.05], [0.45, 1.25], [0.42, 1.42], [0.3, 1.66], [0.2, 1.8], [0.18, 1.95]];
  const g = new THREE.Group();
  const curva = new THREE.SplineCurve(perfil.slice(3).map(([x, y]) => new THREE.Vector2(x, y))).getPoints(24);
  const contorno = [...perfil.slice(0, 3).map(([x, y]) => new THREE.Vector2(x, y)), ...curva];
  g.add(new THREE.Mesh(new THREE.LatheGeometry(contorno, 64), plastico));
  const faixa = new THREE.Mesh(
    new THREE.CylinderGeometry(0.456, 0.456, 0.62, 64, 1, true),
    new THREE.MeshPhysicalMaterial({ map: rotulo, roughness: 0.4 }));
  faixa.position.y = 0.88;
  const tampa = new THREE.Mesh(new THREE.CylinderGeometry(0.215, 0.225, 0.2, 40), azul);
  tampa.position.y = 1.98;
  g.add(faixa, tampa);
  g.rotation.y = (acaso() - 0.5) * 1.2;
  return g;
}

function lata(acaso, cor) {
  const rotulo = textura(512, 256, (p, l, a) => {
    p.fillStyle = cor;
    p.fillRect(0, 0, l, a);
    p.fillStyle = "#fff";
    p.font = "italic 800 74px sans-serif";
    p.fillText("guaraná", 30, a * 0.6);
    p.fillRect(0, a * 0.8, l, 12);
  });
  const metal = new THREE.MeshStandardMaterial({ color: "#d5d8db", metalness: 0.95, roughness: 0.28 });
  const g = new THREE.Group();
  const corpo = new THREE.Mesh(new THREE.CylinderGeometry(0.46, 0.46, 1.5, 56), [
    new THREE.MeshPhysicalMaterial({ map: rotulo, metalness: 0.45, roughness: 0.3, clearcoat: 0.5 }), metal, metal,
  ]);
  corpo.position.y = 0.75;
  const ombro = new THREE.Mesh(new THREE.CylinderGeometry(0.39, 0.46, 0.12, 56), metal);
  ombro.position.y = 1.56;
  const borda = new THREE.Mesh(new THREE.TorusGeometry(0.38, 0.03, 12, 56), metal);
  borda.rotation.x = Math.PI / 2;
  borda.position.y = 1.63;
  const anel = new THREE.Mesh(new THREE.TorusGeometry(0.11, 0.03, 10, 28), metal);
  anel.rotation.x = Math.PI / 2;
  anel.scale.set(1, 1.5, 1);
  anel.position.set(0, 1.65, 0.1);
  g.add(corpo, ombro, borda, anel);
  g.rotation.y = acaso() * Math.PI * 2;
  return g;
}

function engradado(colunas, linhas, passo, cor, altura) {
  const material = new THREE.MeshPhysicalMaterial({ color: cor, roughness: 0.5, clearcoat: 0.15 });
  const g = new THREE.Group();
  const l = colunas * passo + 0.16;
  const p = linhas * passo + 0.16;
  const peca = (x, y, z, sx, sy, sz) => {
    const m = new THREE.Mesh(new RoundedBoxGeometry(sx, sy, sz, 3, 0.03), material);
    m.position.set(x, y, z);
    g.add(m);
  };
  peca(0, 0.04, 0, l, 0.08, p);
  for (const lado of [-1, 1]) {
    for (const [y, h] of [[altura * 0.2, altura * 0.34], [altura * 0.82, altura * 0.3]]) {
      peca(0, y, (lado * p) / 2, l + 0.1, h, 0.1);
      peca((lado * l) / 2, y, 0, 0.1, h, p + 0.1);
    }
    for (let i = 0; i <= colunas; i++) peca((i - colunas / 2) * passo, altura / 2, (lado * p) / 2, 0.12, altura * 0.95, 0.12);
    for (let i = 0; i <= linhas; i++) peca((lado * l) / 2, altura / 2, (i - linhas / 2) * passo, 0.12, altura * 0.95, 0.12);
  }
  for (let i = 1; i < colunas; i++) peca((i - colunas / 2) * passo, altura * 0.3, 0, 0.05, altura * 0.55, p);
  for (let i = 1; i < linhas; i++) peca(0, altura * 0.3, (i - linhas / 2) * passo, l, altura * 0.55, 0.05);
  return g;
}

// faltam: lista de posições vazias, contadas da esquerda para a direita e de cima para baixo
window.montar = ({ tipo, colunas, linhas, faltam = [], giro = 0.3, elevacao = 0.95, semente = 1, tom = 28, cor }) => {
  const acaso = sorteador(semente);
  const cena = new THREE.Scene();
  cena.environment = ambiente;
  cena.environmentIntensity = 0.55;
  cena.background = new THREE.Color("#cfc8bd");
  const piso = madeira(acaso, tom);
  piso.wrapS = piso.wrapT = THREE.RepeatWrapping;
  piso.repeat.set(3, 3);
  const mesa = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.MeshStandardMaterial({ map: piso, roughness: 0.65 }));
  mesa.rotation.x = -Math.PI / 2;
  cena.add(mesa);

  const passo = tipo === "leite" ? 1.05 : 1.04;
  const grupo = new THREE.Group();
  grupo.add(engradado(colunas, linhas, passo, cor ?? (tipo === "leite" ? "#c8362f" : "#e0a11b"), tipo === "leite" ? 1.15 : 0.8));
  for (let i = 0; i < colunas * linhas; i++) {
    if (faltam.includes(i)) continue;
    const item = tipo === "leite" ? garrafaDeLeite(acaso) : lata(acaso, "#0d7a45");
    const c = i % colunas;
    const l = Math.floor(i / colunas);
    item.position.set(
      (c - (colunas - 1) / 2) * passo + (acaso() - 0.5) * 0.04, 0.08,
      (l - (linhas - 1) / 2) * passo + (acaso() - 0.5) * 0.04);
    grupo.add(item);
  }
  grupo.rotation.y = giro;
  grupo.traverse((o) => { o.castShadow = o.receiveShadow = true; });
  mesa.receiveShadow = true;
  cena.add(grupo);

  const sol = new THREE.DirectionalLight("#fff1dd", 2.6);
  sol.position.set(-5 + acaso() * 3, 11, 4 + acaso() * 3);
  sol.castShadow = true;
  sol.shadow.mapSize.set(2048, 2048);
  Object.assign(sol.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8 });
  sol.shadow.radius = 5;
  sol.shadow.bias = -0.0004;
  sol.shadow.normalBias = 0.03;
  cena.add(sol);

  const camera = new THREE.PerspectiveCamera(32, LARGURA / ALTURA, 0.1, 100);
  const distancia = Math.max(colunas * 1.0, linhas * 1.35) * 1.75 + 4.2;
  camera.position.set(0, Math.sin(elevacao) * distancia, Math.cos(elevacao) * distancia);
  camera.lookAt(0, 0.75, 0);
  renderizador.render(cena, camera);
  return renderizador.domElement.toDataURL("image/jpeg", 0.92);
};
document.body.dataset.pronto = "sim";
