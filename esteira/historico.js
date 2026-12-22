// Manda cada decisão para o servidor guardar. A esteira também roda como página solta,
// sem servidor nenhum: nesse caso não há histórico e nada é enviado.
export const comServidor = globalThis.location?.pathname.startsWith("/static/esteira/") ?? false;

let ligado = comServidor;

/** Devolve um aviso para mostrar na primeira falha; depois dela para de tentar até recarregar. */
export async function gravar(caixa, enviar = fetch) {
  if (!ligado) return "";
  let resposta;
  try {
    resposta = await enviar("/api/decisoes", {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(caixa),
    });
  } catch { /* servidor desligado: cai no aviso abaixo */ }
  if (resposta?.ok || !ligado) return "";
  ligado = false;
  // 404 é o histórico desligado de propósito
  return resposta?.status === 404 ? "" : "As decisões pararam de ser gravadas. Recarregue a página para tentar de novo.";
}
