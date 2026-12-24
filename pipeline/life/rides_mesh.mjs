// The drawn triangles of GLBs, for pipeline/life/rides_cast.py: reads lines "IN.glb OUT" from stdin -> OUT.f32 (9 floats a triangle: x, y up, z, world metres), OUT.u8 (its colour, linear bytes: 3 a triangle). Skips what is newer than its GLB.
import { createRequire } from 'node:module'; import { pathToFileURL } from 'node:url'; import { readFileSync, writeFileSync, statSync, existsSync } from 'node:fs'
const req = createRequire(new URL('../../viewer/package.json', import.meta.url)), use = n => import(pathToFileURL(req.resolve(n)))
const { NodeIO } = await use('@gltf-transform/core'), { ALL_EXTENSIONS } = await use('@gltf-transform/extensions'), { MeshoptDecoder } = await use('meshoptimizer')
await MeshoptDecoder.ready; const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder })
for (const line of readFileSync(0, 'utf8').trim().split('\n')) {
  const [from, to] = line.split(' '); if (!from || existsSync(to + '.f32') && statSync(to + '.f32').mtimeMs > statSync(from).mtimeMs) continue
  const d = await io.read(from), parts = []; let n = 0
  for (const o of d.getRoot().listNodes()) if (o.getMesh()) for (const p of o.getMesh().listPrimitives()) { const i = p.getIndices(); parts.push([o.getWorldMatrix(), p, i]); n += (i ? i.getCount() : p.getAttribute('POSITION').getCount()) / 3 }
  const T = new Float32Array(n * 9), C = new Uint8Array(n * 3); let k = 0; const v = [0, 0, 0], c = [1, 1, 1, 1]
  for (const [M, p, i] of parts) {
    const P = p.getAttribute('POSITION'), K = p.getAttribute('COLOR_0'), m = (i ? i.getCount() : P.getCount()) / 3
    for (let t = 0; t < m; t++, k++) for (let j = 0; j < 3; j++) {
      const q = i ? i.getScalar(t * 3 + j) : t * 3 + j; P.getElement(q, v); for (let r = 0; r < 3; r++) T[k * 9 + j * 3 + r] = M[r] * v[0] + M[4 + r] * v[1] + M[8 + r] * v[2] + M[12 + r]
      if (!j && K) { K.getElement(q, c); for (let r = 0; r < 3; r++) C[k * 3 + r] = Math.round(c[r] * 255) }
    }
  }
  writeFileSync(to + '.u8', C); writeFileSync(to + '.f32', T)
}
