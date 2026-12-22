// Uso: node gerar.js lista.json pasta
// lista.json: [{ "nome": "leite-falta-1", "tipo": "leite", "colunas": 3, "linhas": 2, "faltam": [4] }]
import { createServer } from "node:http";
import { readFile, writeFile, mkdir } from "node:fs/promises";
import { createRequire } from "node:module";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";

const { chromium } = createRequire(import.meta.url)("playwright");
const aqui = fileURLToPath(new URL(".", import.meta.url));
const [lista = "exemplos.json", pasta = "../../web/static/web/exemplos"] = process.argv.slice(2);
const tipos = { ".html": "text/html", ".js": "text/javascript" };

const servidor = createServer(async (req, res) => {
  try {
    const caminho = normalize(new URL(req.url, "http://x").pathname);
    res.setHeader("content-type", tipos[extname(caminho)] ?? "application/octet-stream");
    res.end(await readFile(join(aqui, caminho)));
  } catch {
    res.writeHead(404).end();
  }
}).listen(0, "127.0.0.1");
await new Promise((pronto) => servidor.once("listening", pronto));

const navegador = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
const pagina = await navegador.newPage();
pagina.on("pageerror", (erro) => console.error(erro.message));
await pagina.goto(`http://127.0.0.1:${servidor.address().port}/cena.html`);
await pagina.waitForSelector("body[data-pronto]");
await mkdir(pasta, { recursive: true });
for (const cena of JSON.parse(await readFile(lista, "utf8"))) {
  const imagem = await pagina.evaluate((c) => window.montar(c), cena);
  await writeFile(join(pasta, `${cena.nome}.jpg`), Buffer.from(imagem.split(",")[1], "base64"));
  console.log(cena.nome);
}
await navegador.close();
servidor.close();
