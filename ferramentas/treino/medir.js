// Uso: node medir.js [caixas por condição] [modelos separados por vírgula]
import { abrir, servir } from "./servidor.js";

const [caixas = "200", modelos = "normal,mini"] = process.argv.slice(2);
const condicoes = {
  Normal: { velocidade: 3, luz: 1 },
  "Esteira rápida": { velocidade: 9, luz: 1 },
  "Luz fraca": { velocidade: 3, luz: 0.14 },
  "Rápida no escuro": { velocidade: 11, luz: 0.08 },
};
const servidor = await servir();
const tarefas = [];
for (const modelo of modelos.split(",")) {
  for (const [nome, c] of Object.entries(condicoes)) {
    for (const umQuadro of [false, true]) tarefas.push({ nome, modelo, ...c, umQuadro, caixas: Number(caixas) });
  }
}
const linhas = [];
async function trabalhar() {
  const { navegador, aba } = await abrir(servidor, "medir.html");
  for (let t = tarefas.shift(); t; t = tarefas.shift()) {
    const r = await aba.evaluate((p) => window.medir(p), t);
    linhas.push({ condicao: t.nome, modelo: t.modelo, modo: t.umQuadro ? "um quadro" : "rastreio", acertos: r.boasAprovadas + r.ruinsRejeitadas, ...r });
    console.error(`${t.modelo}, ${t.nome}, ${t.umQuadro ? "um quadro" : "rastreio"}: pronto`);
  }
  await navegador.close();
}
await Promise.all(Array.from({ length: 4 }, trabalhar));
linhas.sort((a, b) => `${a.modelo}${a.modo}${a.condicao}`.localeCompare(`${b.modelo}${b.modo}${b.condicao}`));
console.table(linhas);
servidor.close();
