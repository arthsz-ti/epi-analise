// Servidor de arquivos e navegador usados por gerar.js e medir.js.
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";

const { chromium } = createRequire(import.meta.url)("playwright");
const raiz = fileURLToPath(new URL("../..", import.meta.url));
const tipos = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm" };

export async function servir() {
  const servidor = createServer(async (req, res) => {
    try {
      const caminho = normalize(new URL(req.url, "http://x").pathname);
      const corpo = await readFile(join(raiz, caminho));
      res.setHeader("content-type", tipos[extname(caminho)] ?? "application/octet-stream");
      res.end(corpo);
    } catch {
      res.writeHead(404).end();
    }
  }).listen(0, "127.0.0.1");
  await new Promise((pronto) => servidor.once("listening", pronto));
  return servidor;
}

export async function abrir(servidor, pagina) {
  const navegador = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
  const aba = await navegador.newPage();
  aba.on("pageerror", (erro) => console.error(erro.message));
  await aba.goto(`http://127.0.0.1:${servidor.address().port}/ferramentas/treino/${pagina}`);
  await aba.waitForSelector("body[data-pronto]", { state: "attached" });
  return { navegador, aba };
}
