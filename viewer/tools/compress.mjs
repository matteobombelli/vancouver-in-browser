// Meshopt-compress GLBs in place. Positions keep 14 bits (about 3 cm over a 500 m tile), or extras.bits.
import { NodeIO, Logger } from '@gltf-transform/core'; import { EXTMeshoptCompression, KHRMeshQuantization } from '@gltf-transform/extensions'
import { reorder, quantize, joinPrimitives } from '@gltf-transform/functions'; import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer'
import { readdirSync, statSync } from 'node:fs'; import { join } from 'node:path'; import { simplify } from './simplify.mjs'
await MeshoptEncoder.ready; await MeshoptDecoder.ready
const io = new NodeIO().setLogger(new Logger(Logger.Verbosity.WARN)).registerExtensions([EXTMeshoptCompression, KHRMeshQuantization]).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder })
const walk = d => readdirSync(d).flatMap(f => { const p = join(d, f); return statSync(p).isDirectory() ? walk(p) : p.endsWith('.glb') ? [p] : [] })
let a = 0, b = 0
for (const f of walk(process.argv[2])) {
  const doc = await io.read(f); doc.setLogger(new Logger(Logger.Verbosity.ERROR)); if (doc.getRoot().listExtensionsUsed().some(e => e.extensionName === 'EXT_meshopt_compression')) continue
  a += statSync(f).size
  // extras.simplify = metres: a coarse copy for the distance; it needs POSITION, NORMAL and COLOR_0, and loses whatever else it has
  for (const n of doc.getRoot().listNodes()) if (n.getExtras().simplify) {
    const { simplify: metres, ...rest } = n.getExtras(); n.setExtras(rest)
    for (const p of n.getMesh().listPrimitives()) {
      const [P, N, C] = ['POSITION', 'NORMAL', 'COLOR_0'].map(k => p.getAttribute(k)), own = [], v = []; for (let i = 0; i < P.getCount(); i++) own.push(...N.getElement(i, v).slice(0, 3), ...C.getElement(i, v).slice(0, 3), v[3] ?? 1)
      const g = simplify({ pos: P.getArray(), own, index: p.getIndices().getArray(), wide: 7 }, metres); if (!g.I.length) continue
      for (const k of p.listSemantics()) if (!['POSITION', 'NORMAL', 'COLOR_0'].includes(k)) p.setAttribute(k, null)
      P.setArray(g.pos); N.setArray(g.nor).setNormalized(true); C.setArray(g.col).setType('VEC4').setNormalized(true); p.getIndices().setArray(g.I)
    }
  }
  await doc.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }))
  // extras.cells = [name of each primitive's 500 m leaf]: join them into one, and say where each leaf's triangles are (viewer/src/core/tileset.ts draws them one by one)
  for (const n of doc.getRoot().listNodes()) if (Array.isArray(n.getExtras().cells)) {
    const m = n.getMesh(), ps = m.listPrimitives(), cells = {}; let at = 0
    ps.forEach((p, i) => { const k = p.getIndices().getCount(); cells[n.getExtras().cells[i]] = [at, k]; at += k })
    const one = ps.length > 1 ? joinPrimitives(ps) : ps[0]; for (const p of ps) if (p !== one) { m.removePrimitive(p); p.dispose() }
    if (one !== ps[0]) m.addPrimitive(one); n.setExtras({ ...n.getExtras(), cells })
  }
  // extras.bits: a finer grid than 14 bits for the positions of a mesh that reaches far (its heights are rounded to the same step)
  let bits = 14; for (const n of doc.getRoot().listNodes()) if (n.getExtras().bits) { const { bits: k, ...rest } = n.getExtras(); bits = k; n.setExtras(rest) }
  await doc.transform(quantize({ quantizePosition: bits, quantizeNormal: 8, quantizeTexcoord: 14, pattern: /^(POSITION|NORMAL|TEXCOORD_\d+)$/ }))
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER })
  await io.write(f, doc); b += statSync(f).size
}
console.log(`compressed ${(a / 1e6).toFixed(1)} MB -> ${(b / 1e6).toFixed(1)} MB`)
