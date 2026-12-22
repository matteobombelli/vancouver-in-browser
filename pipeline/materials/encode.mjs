// Raw RGBA slices -> one KTX2 texture array (ETC1S, linear, mips that wrap). usage: node encode.mjs IN.rgba OUT.ktx2 SIZE LAYERS QUALITY RDO
import { readFileSync, writeFileSync } from 'node:fs'
const BASIS = (await import(new URL('../../viewer/node_modules/ktx2-encoder/dist/basis/basis_encoder.js', import.meta.url))).default
const [src, out, S, N, Q, R] = process.argv.slice(2), size = +S, raw = new Uint8Array(readFileSync(src)), m = await BASIS({ print() {} }); m.initializeBasis()
const e = new m.BasisEncoder(), step = size * size * 4
e.setTexType(1); e.setCreateKTX2File(true); e.setUASTC(false); e.setPerceptual(false); e.setKTX2AndBasisSRGBTransferFunc(false)
e.setMipGen(true); e.setMipSRGB(false); e.setMipWrapping(true); e.setQualityLevel(+Q); e.setETC1SCompressionLevel(2); e.setEndpointRDOThresh(+R); e.setSelectorRDOThresh(+R)
for (let i = 0; i < +N; i++) e.setSliceSourceImage(i, raw.slice(i * step, (i + 1) * step), size, size, 0)
const buf = new Uint8Array(raw.length * 2), n = e.encode(buf); if (!n) throw new Error('encoding failed ' + out)
writeFileSync(out, buf.slice(0, n)); console.log(out.split('/').pop(), (n / 1024) | 0, 'KB')
