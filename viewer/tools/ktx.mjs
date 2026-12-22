// isPerceptual off: 30% less colour drift on near-grey ground, same size (measured on a 1024 px crop)
// PNG -> KTX2 (stays compressed on the graphics card). usage: node viewer/tools/ktx.mjs [--uastc] IN.png [IN.png...]   writes IN.ktx2 next to each
import { encodeToKTX2 } from 'ktx2-encoder'; import { PNG } from 'pngjs'; import { readFileSync, writeFileSync } from 'node:fs'
const a = process.argv.slice(2), uastc = a[0] === '--uastc'; if (uastc) a.shift()
const imageDecoder = async b => { const p = PNG.sync.read(Buffer.from(b)); return { width: p.width, height: p.height, data: new Uint8Array(p.data) } }
for (const f of a) {
  const t = performance.now(), src = readFileSync(f), k = await encodeToKTX2(new Uint8Array(src), { isUASTC: uastc, generateMipmap: true, isSetKTX2SRGBTransferFunc: true, isPerceptual: false, qualityLevel: 160, compressionLevel: 1, needSupercompression: uastc, imageDecoder })
  writeFileSync(f.replace(/\.png$/, '.ktx2'), k); console.log(f.split('/').pop(), `${(src.length / 1024) | 0} KB -> ${(k.length / 1024) | 0} KB in ${((performance.now() - t) / 1000).toFixed(1)} s`)
}
