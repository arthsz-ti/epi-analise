// Acompanha cada caixa de um quadro ao outro e só decide na linha,
// somando tudo o que foi visto. Um quadro ruim sozinho não derruba a decisão.
export const NOMES = ["caixa", "garrafa", "sem tampa", "vazio"];

const QUADROS_SEM_VER = 10;
const CERTEZA = 0.65;
const VISTAS_MINIMAS = 2;
const ALTURA_LUGAR = 1.7;
const ALTURA_CAIXA = 0.55;

export class Rastreador {
  constructor({ paraEsteira, lugar, lugares, linha, avisar = () => {} }) {
    Object.assign(this, { paraEsteira, lugar, lugares, linha, avisar });
    this.trilhas = [];
    this.proxima = 1;
  }

  // objetos: o que a rede viu; momento: segundos; velocidade: a que a esteira informa
  atualizar(objetos, momento, velocidade) {
    const vistas = objetos
      .filter((o) => o.classe === 0 && o.nota > 0.45)
      .map((o) => {
        const [x, z] = this.paraEsteira((o.caixa[0] + o.caixa[2]) / 2, (o.caixa[1] + o.caixa[3]) / 2, ALTURA_CAIXA);
        return { ...o, x, z };
      });

    for (const t of this.trilhas) t.previsto = t.x + velocidade * (momento - t.momento);
    const pares = this.trilhas
      .flatMap((t) => vistas.map((v) => ({ t, v, longe: Math.abs(v.x - t.previsto) })))
      .filter((p) => p.longe < 1.4)
      .sort((a, b) => a.longe - b.longe);
    const casadas = new Set();
    for (const { t, v } of pares) {
      if (casadas.has(t) || casadas.has(v)) continue;
      casadas.add(t).add(v);
      if (t.perdida >= 2) this.avisar("ponte", t, `Sumiu por ${t.perdida} quadros e foi reencontrada`);
      Object.assign(t, { x: v.x, z: v.z, momento, caixa: v.caixa, nota: v.nota, perdida: 0 });
    }
    for (const t of this.trilhas) if (!casadas.has(t)) t.perdida++;
    for (const v of vistas) {
      if (casadas.has(v) || v.x > this.linha - 0.4) continue;
      const t = {
        numero: this.proxima++, x: v.x, z: v.z, momento, caixa: v.caixa, nota: v.nota, perdida: 0, quadros: 0,
        lugares: Array.from({ length: this.lugares }, () => ({ votos: [0, 0, 0, 0], vistas: 0, ultima: 0, nota: 0 })),
        veredito: null,
      };
      this.trilhas.push(t);
      casadas.add(t);
    }

    for (const t of this.trilhas) if (t.perdida === 0) this.#lerLugares(t, objetos);
    for (const t of this.trilhas) {
      if (!t.veredito && t.x + velocidade * (momento - t.momento) >= this.linha) {
        t.veredito = this.julgar(t);
        this.avisar("decisao", t);
      }
    }
    this.trilhas = this.trilhas.filter((t) => t.perdida < QUADROS_SEM_VER);
  }

  #lerLugares(t, objetos) {
    t.quadros++;
    const escolhas = [];
    for (const o of objetos) {
      if (o.classe === 0) continue;
      const [x, z] = this.paraEsteira((o.caixa[0] + o.caixa[2]) / 2, (o.caixa[1] + o.caixa[3]) / 2, ALTURA_LUGAR);
      for (let i = 0; i < this.lugares; i++) {
        const [lx, lz] = this.lugar(i);
        const longe = Math.hypot(x - t.x - lx, z - t.z - lz);
        if (longe < 0.55) escolhas.push({ i, o, longe });
      }
    }
    escolhas.sort((a, b) => a.longe - b.longe);
    const usados = new Set();
    for (const { i, o } of escolhas) {
      const chave = `lugar${i}`;
      if (usados.has(o) || usados.has(chave)) continue;
      usados.add(o).add(chave);
      const l = t.lugares[i];
      if (l.ultima && l.ultima !== o.classe && !t.veredito) {
        this.avisar("troca", t, `Lugar ${i + 1} mudou de ${NOMES[l.ultima]} para ${NOMES[o.classe]}`);
      }
      l.ultima = o.classe;
      l.nota = o.nota;
      if (t.veredito) continue;
      l.votos[o.classe] += o.nota;
      l.vistas++;
    }
  }

  julgar(t) {
    const lugares = t.lugares.map(({ votos, vistas }) => {
      const total = votos.reduce((a, b) => a + b, 0);
      const classe = votos.indexOf(Math.max(...votos));
      const certeza = total ? votos[classe] / total : 0;
      return vistas < VISTAS_MINIMAS || certeza < CERTEZA ? { classe: null, certeza } : { classe, certeza };
    });
    const conta = (c) => lugares.filter((l) => l.classe === c).length;
    const [faltam, semTampa, duvidas] = [conta(3), conta(2), conta(null)];
    return { situacao: faltam + semTampa ? "rejeitada" : duvidas ? "conferir" : "aprovada", faltam, semTampa, duvidas, lugares };
  }
}

export function explicar({ situacao, faltam, semTampa, duvidas }) {
  if (situacao === "aprovada") return "Completa";
  const partes = [];
  if (faltam) partes.push(`${faltam === 1 ? "falta" : "faltam"} ${faltam}`);
  if (semTampa) partes.push(`${semTampa} sem tampa`);
  if (!partes.length) partes.push(`${duvidas} ${duvidas === 1 ? "lugar" : "lugares"} em dúvida`);
  const texto = partes.join(" e ");
  return texto[0].toUpperCase() + texto.slice(1);
}
