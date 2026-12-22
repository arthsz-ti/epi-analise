// Uso: node gerar.js pasta quantidade [processos]
// Tira fotos aleatórias da esteira e grava junto a resposta certa de cada uma.
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { abrir, servir } from "./servidor.js";

const [pasta = "fotos", quantidade = "100", processos = "3"] = process.argv.slice(2);
await mkdir(pasta, { recursive: true });
const servidor = await servir();
const respostas = [];
let proxima = 0;

async function trabalhar() {
  const { navegador, aba } = await abrir(servidor, "gerar.html");
  while (proxima < Number(quantidade)) {
    const nome = `${String(proxima++).padStart(5, "0")}.png`;
    const { foto, objetos } = await aba.evaluate(() => window.sortear());
    await writeFile(join(pasta, nome), Buffer.from(foto.split(",")[1], "base64"));
    respostas.push({ foto: nome, objetos });
  }
  await navegador.close();
}

await Promise.all(Array.from({ length: Number(processos) }, trabalhar));
respostas.sort((a, b) => a.foto.localeCompare(b.foto));
await writeFile(join(pasta, "respostas.json"), JSON.stringify(respostas));
servidor.close();
