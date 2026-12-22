import assert from "node:assert/strict";
import { test } from "node:test";
import { Rastreador, explicar } from "../esteira/rastreio.js";
import { lerMapa } from "../esteira/leitura.js";

// câmera de mentira: 40 pixels por unidade, vista reta de cima
const paraEsteira = (px, py) => [(px - 160) / 40, (py - 96) / 40];
const lugar = (i) => [(i % 3) - 1, Math.floor(i / 3) - 0.5];
const caixaEm = (x, z, meio) => [160 + (x - meio) * 40, 96 + (z - meio) * 40, 160 + (x + meio) * 40, 96 + (z + meio) * 40];

function foto(x, classes) {
  const objetos = [{ classe: 0, nota: 0.9, caixa: caixaEm(x, 0, 1.5) }];
  classes.forEach((classe, i) => {
    const [lx, lz] = lugar(i);
    if (classe) objetos.push({ classe, nota: 0.9, caixa: caixaEm(x + lx, lz, 0.4) });
  });
  return objetos;
}

function passar(classesPorQuadro, { velocidade = 3 } = {}) {
  const avisos = [];
  const r = new Rastreador({ paraEsteira, lugar, lugares: 6, linha: 1.7, avisar: (tipo, t, texto) => avisos.push({ tipo, t, texto }) });
  for (let q = 0; q < 40; q++) {
    const x = -3 + q * 0.05 * velocidade;
    const classes = classesPorQuadro(q);
    r.atualizar(classes ? foto(x, classes) : [], q * 0.05, velocidade);
  }
  return { decisoes: avisos.filter((a) => a.tipo === "decisao").map((a) => a.t.veredito), avisos };
}

const boa = [1, 1, 1, 1, 1, 1];

test("caixa completa é aprovada uma vez só", () => {
  const { decisoes } = passar(() => boa);
  assert.deepEqual(decisoes.map((d) => d.situacao), ["aprovada"]);
});

test("garrafa faltando e garrafa sem tampa rejeitam, com o motivo certo", () => {
  const [d] = passar(() => [1, 3, 1, 1, 2, 1]).decisoes;
  assert.equal(d.situacao, "rejeitada");
  assert.equal(explicar(d), "Falta 1 e 1 sem tampa");
  assert.deepEqual(d.lugares.map((l) => l.classe), [1, 3, 1, 1, 2, 1]);
});

test("um quadro errado não muda a decisão", () => {
  assert.equal(passar((q) => (q === 12 ? [3, 3, 1, 1, 1, 1] : boa)).decisoes[0].situacao, "aprovada");
});

test("caixa que some por alguns quadros continua a mesma", () => {
  const { decisoes, avisos } = passar((q) => (q > 8 && q < 14 ? null : boa));
  assert.equal(decisoes.length, 1);
  assert.equal(avisos.filter((a) => a.tipo === "ponte").length, 1);
});

test("lugar que a rede não viu vai para conferência, não para aprovada", () => {
  const [d] = passar(() => [1, 1, 0, 1, 1, 1]).decisoes;
  assert.equal(d.situacao, "conferir");
  assert.equal(explicar(d), "1 lugar em dúvida");
});

test("votos divididos viram dúvida", () => {
  assert.equal(passar((q) => (q % 2 ? boa : [2, 1, 1, 1, 1, 1])).decisoes[0].situacao, "conferir");
});

test("duas caixas próximas não se misturam", () => {
  const vereditos = [];
  const r = new Rastreador({ paraEsteira, lugar, lugares: 6, linha: 1.7, avisar: (tipo, t) => tipo === "decisao" && vereditos.push(t.veredito.situacao) });
  for (let q = 0; q < 70; q++) {
    const x = -3 + q * 0.15;
    r.atualizar([...foto(x, boa), ...foto(x - 3.6, [1, 1, 3, 1, 1, 1])], q * 0.05, 3);
  }
  assert.deepEqual(vereditos, ["aprovada", "rejeitada"]);
});

test("mapa da rede vira caixa em pixels", () => {
  const mapa = new Float32Array(12 * 24 * 40);
  const i = 5 * 40 + 10;
  mapa[2 * 960 + i] = 0.8;
  for (const m of [0, 1, 2, 3]) mapa[(8 + m) * 960 + i] = 0.5;
  assert.deepEqual(lerMapa(mapa).map((o) => [o.classe, o.caixa]), [[2, [68, 28, 100, 60]]]);
});
