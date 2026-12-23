// Coarse copies of the landmarks for the distance, made by simplifying what is there. Run it again when a landmark was rebuilt: node viewer/tools/far.mjs [TILES]
// landmarks/mid/<slug>.glb is true to 0.6 m (drawn beyond 700 m: 0.7 pixels; small sculptures, of which nothing would be left, to 0.3 or 0.15 m); landmarks/far.glb has them all in one file, one node each, true to 2.2 m (beyond 2500 m)
import { Document, NodeIO, Logger } from '@gltf-transform/core'; import { EXTMeshoptCompression, KHRMeshQuantization } from '@gltf-transform/extensions'
import { reorder, quantize } from '@gltf-transform/functions'; import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer'
import { mkdirSync, readFileSync, renameSync, statSync } from 'node:fs'; import { dirname, join } from 'node:path'; import { fileURLToPath } from 'node:url'; import { simplify } from './simplify.mjs'
await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready])
const io = new NodeIO().setLogger(new Logger(Logger.Verbosity.ERROR)).registerExtensions([EXTMeshoptCompression, KHRMeshQuantization]).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder })
const TILES = process.argv[2] ?? join(dirname(fileURLToPath(import.meta.url)), '../public/tiles')

/** Every triangle of a file in world space: positions, and per vertex the 12 numbers normal, colour, surface, glow. */
async function read(file) {
  const doc = await io.read(file), pos = [], own = [], index = []
  for (const node of doc.getRoot().listNodes()) for (const p of node.getMesh()?.listPrimitives() ?? []) {
    const M = node.getWorldMatrix(), P = p.getAttribute('POSITION'), N = p.getAttribute('NORMAL'), C = p.getAttribute('COLOR_0'), I = p.getIndices(), k = pos.length / 3, a = [], m = p.getMaterial(); let extra = []
    { // the same sums as in landmarks.ts
      const r = m?.getRoughnessFactor() ?? 1, t = m?.getMetallicFactor() ?? 1, e = m?.getEmissiveFactor() ?? [0, 0, 0], s = m?.getExtension('KHR_materials_emissive_strength')?.getEmissiveStrength() ?? 1
      extra = [r, t, r < .25 && t > .2 && !e.some(x => x) ? 1 : 0, ...e.map(x => Math.min(Math.sqrt(x * s / 4), 1))]
    }
    for (let i = 0; i < P.getCount(); i++) { const [x, y, z] = P.getElement(i, a); pos.push(M[0] * x + M[4] * y + M[8] * z + M[12], M[1] * x + M[5] * y + M[9] * z + M[13], M[2] * x + M[6] * y + M[10] * z + M[14]); own.push(...N.getElement(i, a).slice(0, 3), ...C.getElement(i, a).slice(0, 3), ...extra) }
    for (let i = 0; i < I.getCount(); i++) index.push(I.getScalar(i) + k)
  }
  return { pos, own, index, wide: 12 }
}
function add(doc, name, g, at) {
  const b = doc.getRoot().listBuffers()[0] ?? doc.createBuffer(), acc = (type, a, norm) => doc.createAccessor().setType(type).setArray(a).setNormalized(!!norm).setBuffer(b), p = doc.createPrimitive().setIndices(acc('SCALAR', g.I)).setAttribute('POSITION', acc('VEC3', g.pos)).setAttribute('NORMAL', acc('VEC3', g.nor, true)).setAttribute('COLOR_0', acc('VEC4', g.col, true))
  if (g.surf) p.setAttribute('_SURF', acc('VEC4', g.surf, true)).setAttribute('_GLOW', acc('VEC4', g.glow, true))
  ;(doc.getRoot().listScenes()[0] ?? doc.createScene()).addChild(doc.createNode(name).setMesh(doc.createMesh(name).addPrimitive(p)).setTranslation(at))
}
async function write(doc, file) {
  await doc.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }), quantize({ quantizePosition: 14, quantizeNormal: 8, pattern: /^(POSITION|NORMAL)$/ }))
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER })
  mkdirSync(dirname(file), { recursive: true }); const t = join(dirname(file), `.${process.pid}.glb`); await io.write(t, doc); renameSync(t, file); return statSync(file).size
}
const list = JSON.parse(readFileSync(join(TILES, 'landmarks/index.json'), 'utf8')), doc = new Document(), n = [0, 0, 0]; doc.setLogger(new Logger(Logger.Verbosity.ERROR)); let bytes = 0
for (const l of list) {
  const at = [l.x, 0, l.z], full = await read(join(TILES, 'landmarks', l.slug + '.glb')), mid = [.6, .3, .15].map(e => () => simplify(full, e, at)).reduce((m, f) => m?.I.length ? m : f(), null), far = simplify(full, 2.2, at), one = new Document(); one.setLogger(new Logger(Logger.Verbosity.ERROR))
  if (mid.I.length) { add(one, l.slug, mid, at); bytes += await write(one, join(TILES, 'landmarks/mid', l.slug + '.glb')) }
  if (far.I.length) add(doc, l.slug, far, at)
  n[0] += full.index.length / 3; n[1] += mid.I.length / 3; n[2] += far.I.length / 3; if (process.env.SAY) console.log(l.slug, l.size, full.index.length / 3, mid.I.length / 3, far.I.length / 3)
}
console.log('landmarks', list.length, 'triangles', n.join(' -> '), 'bytes: mid', bytes, 'far', await write(doc, join(TILES, 'landmarks/far.glb')))
