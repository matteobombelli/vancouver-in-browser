// Like viewer/tools/compress.mjs, but 16-bit positions: 14 bits would wobble 12 cm paint lines by +-1.5 cm.
import { createRequire } from 'node:module'; import { readdirSync } from 'node:fs'; import { pathToFileURL } from 'node:url'
const req = createRequire(new URL('../../viewer/package.json', import.meta.url)), use = n => import(pathToFileURL(req.resolve(n)))
const { NodeIO, Logger } = await use('@gltf-transform/core'), { EXTMeshoptCompression, KHRMeshQuantization } = await use('@gltf-transform/extensions'), { reorder, quantize } = await use('@gltf-transform/functions'), { MeshoptEncoder } = await use('meshoptimizer')
await MeshoptEncoder.ready
const io = new NodeIO().setLogger(new Logger(Logger.Verbosity.WARN)).registerExtensions([EXTMeshoptCompression, KHRMeshQuantization]).registerDependencies({ 'meshopt.encoder': MeshoptEncoder })
for (const f of readdirSync(process.argv[2]).filter(f => f.endsWith('.glb'))) {
  const path = `${process.argv[2]}/${f}`, doc = await io.read(path)
  await doc.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }), quantize({ quantizePosition: 16, quantizeNormal: 8, pattern: /^(POSITION|NORMAL)$/ }))
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER })
  await io.write(path, doc)
}
