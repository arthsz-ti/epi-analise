// Do mapa que a rede devolve para uma lista de objetos.
const COLUNAS = 40;
const LINHAS = 24;
const SALTO = 8;
const CELULAS = COLUNAS * LINHAS;

export function lerMapa(mapa, corte = 0.35) {
  const objetos = [];
  for (const [classes, medidas] of [[[0], 4], [[1, 2, 3], 8]]) {
    const melhor = new Float32Array(CELULAS);
    const qual = new Uint8Array(CELULAS);
    for (const c of classes) {
      for (let i = 0; i < CELULAS; i++) {
        const nota = mapa[c * CELULAS + i];
        if (nota > melhor[i]) {
          melhor[i] = nota;
          qual[i] = c;
        }
      }
    }
    for (let y = 0; y < LINHAS; y++) {
      for (let x = 0; x < COLUNAS; x++) {
        const i = y * COLUNAS + x;
        if (melhor[i] < corte || !topo(melhor, x, y)) continue;
        const [e, t, d, b] = [0, 1, 2, 3].map((m) => mapa[(medidas + m) * CELULAS + i] * 32);
        const cx = (x + 0.5) * SALTO;
        const cy = (y + 0.5) * SALTO;
        objetos.push({ classe: qual[i], nota: melhor[i], caixa: [cx - e, cy - t, cx + d, cy + b] });
      }
    }
  }
  return objetos;
}

function topo(notas, x, y) {
  const i = y * COLUNAS + x;
  for (let dy = -1; dy <= 1; dy++) {
    for (let dx = -1; dx <= 1; dx++) {
      const [vx, vy] = [x + dx, y + dy];
      if ((dx || dy) && vx >= 0 && vy >= 0 && vx < COLUNAS && vy < LINHAS) {
        const v = notas[vy * COLUNAS + vx];
        // no empate fica só o primeiro
        if (v > notas[i] || (v === notas[i] && vy * COLUNAS + vx < i)) return false;
      }
    }
  }
  return true;
}
