// Roda a rede fora da página, para a esteira não engasgar.
import * as ort from "./lib/ort.wasm.bundle.min.mjs";
import { lerMapa } from "./leitura.js";

ort.env.wasm.wasmPaths = { wasm: new URL("./lib/ort-wasm-simd-threaded.wasm", import.meta.url).href };
ort.env.wasm.numThreads = 1;
let sessao;

self.onmessage = async ({ data }) => {
  try {
    if (data.modelo) {
      sessao = await ort.InferenceSession.create(new URL(`./modelos/${data.modelo}.onnx`, import.meta.url).href, { executionProviders: ["wasm"] });
      self.postMessage({ pronto: data.modelo });
      return;
    }
    const { pixels, largura, altura, momento } = data;
    const inicio = performance.now();
    const area = largura * altura;
    const foto = new Float32Array(area * 3);
    for (let i = 0; i < area; i++) for (let c = 0; c < 3; c++) foto[c * area + i] = pixels[i * 4 + c];
    const { mapa } = await sessao.run({ foto: new ort.Tensor("float32", foto, [1, 3, altura, largura]) });
    self.postMessage({ objetos: lerMapa(mapa.data), momento, tempo: performance.now() - inicio });
  } catch (erro) {
    self.postMessage({ erro: String(erro?.message ?? erro) });
  }
};
