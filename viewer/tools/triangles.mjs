// Every GLB of a folder as plain triangles in its own metres (x, y up, z): node tools/triangles.mjs IN_DIR OUT_DIR -> OUT_DIR/<name>.f32
import { NodeIO } from '@gltf-transform/core'; import { EXTMeshoptCompression, KHRMeshQuantization } from '@gltf-transform/extensions'
import { MeshoptDecoder } from 'meshoptimizer'; import { readdirSync, writeFileSync, mkdirSync, statSync, existsSync } from 'node:fs'
await MeshoptDecoder.ready; const [IN, OUT] = process.argv.slice(2); mkdirSync(OUT, { recursive: true })
const io = new NodeIO().registerExtensions([EXTMeshoptCompression, KHRMeshQuantization]).registerDependencies({ 'meshopt.decoder': MeshoptDecoder })
for (const f of readdirSync(IN).filter(f => f.endsWith('.glb'))) {
  const to = `${OUT}/${f.slice(0, -4)}.f32`; if (existsSync(to) && statSync(to).mtimeMs > statSync(`${IN}/${f}`).mtimeMs) continue
  const doc = await io.read(`${IN}/${f}`), out = []
  for (const n of doc.getRoot().listNodes()) { const m = n.getMesh(); if (!m) continue; const M = n.getWorldMatrix()
    for (const p of m.listPrimitives()) { const P = p.getAttribute('POSITION'), I = p.getIndices(), v = [0, 0, 0], N = I ? I.getCount() : P.getCount()
      for (let i = 0; i < N; i++) { P.getElement(I ? I.getScalar(i) : i, v); for (let r = 0; r < 3; r++) out.push(M[r] * v[0] + M[4 + r] * v[1] + M[8 + r] * v[2] + M[12 + r]) } } }
  writeFileSync(to, new Uint8Array(new Float32Array(out).buffer))
}
