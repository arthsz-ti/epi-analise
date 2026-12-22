import assert from "node:assert/strict";
import { test } from "node:test";

// o módulo decide ao carregar se há servidor, então cada caso carrega o seu
const carregar = (caminho, n) => {
  globalThis.location = { pathname: caminho };
  return import(`../esteira/historico.js?${n}`);
};

test("página solta não envia nada", async () => {
  const { comServidor, gravar } = await carregar("/index.html", 1);
  assert.equal(comServidor, false);
  assert.equal(await gravar({}, () => assert.fail("enviou")), "");
});

test("avisa uma vez e para de tentar quando o servidor cai", async () => {
  const { gravar } = await carregar("/static/esteira/index.html", 2);
  let envios = 0;
  const responder = (ok, status) => async () => (envios++, { ok, status });
  assert.equal(await gravar({}, responder(true, 201)), "");
  assert.match(await gravar({}, responder(false, 503)), /pararam de ser gravadas/);
  assert.equal(await gravar({}, responder(true, 201)), "");
  assert.equal(envios, 2);
});

test("histórico desligado no servidor não vira aviso", async () => {
  const { gravar } = await carregar("/static/esteira/index.html", 3);
  assert.equal(await gravar({}, async () => ({ ok: false, status: 404 })), "");
});
