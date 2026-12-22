// Meshopt-compress GLBs in place. Positions keep 14 bits (about 3 cm over a 500 m tile).
import { NodeIO, Logger } from '@gltf-transform/core'; import { EXTMeshoptCompression, KHRMeshQuantization } from '@gltf-transform/extensions'
import { reorder, quantize } from '@gltf-transform/functions'; import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer'
import { readdirSync, statSync } from 'node:fs'; import { join } from 'node:path'
await MeshoptEncoder.ready; await MeshoptDecoder.ready
const io = new NodeIO().setLogger(new Logger(Logger.Verbosity.WARN)).registerExtensions([EXTMeshoptCompression, KHRMeshQuantization]).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder })
const walk = d => readdirSync(d).flatMap(f => { const p = join(d, f); return statSync(p).isDirectory() ? walk(p) : p.endsWith('.glb') ? [p] : [] })
let a = 0, b = 0
for (const f of walk(process.argv[2])) {
  const doc = await io.read(f); doc.setLogger(new Logger(Logger.Verbosity.ERROR)); if (doc.getRoot().listExtensionsUsed().some(e => e.extensionName === 'EXT_meshopt_compression')) continue
  a += statSync(f).size
  await doc.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }), quantize({ quantizePosition: 14, quantizeNormal: 8, quantizeTexcoord: 14, pattern: /^(POSITION|NORMAL|TEXCOORD_\d+)$/ }))
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER })
  await io.write(f, doc); b += statSync(f).size
}
console.log(`compressed ${(a / 1e6).toFixed(1)} MB -> ${(b / 1e6).toFixed(1)} MB`)
