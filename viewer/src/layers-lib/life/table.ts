/** Named arrays in one file, written by pipeline/life/table.py. Views on the buffer; only columns stored as differences or with their bytes apart are copied (how they are stored: see there). Works in a worker too: fetch on the main thread (core/unzip.ts unpacks published files there) and hand the buffer over. */
export type Column = Int8Array | Uint8Array | Int16Array | Uint16Array | Int32Array | Uint32Array | Float32Array
export type Table = Record<string, { data: Column; /** items a row */ wide: number; rows: number }>
const TYPE = { i1: Int8Array, u1: Uint8Array, i2: Int16Array, u2: Uint16Array, i4: Int32Array, u4: Uint32Array, f4: Float32Array } as Record<string, new (b: ArrayBuffer, at: number, n: number) => Column>
// Undo the differences. One loop for each size of number (the engine is ten times slower in one loop for all types); sums wrap alike with and without a sign.
const sum1 = (a: Int8Array, w: number) => { for (let i = w; i < a.length; i++) a[i] += a[i - w] }
const sum2 = (a: Int16Array, w: number) => { for (let i = w; i < a.length; i++) a[i] += a[i - w] }
const sum4 = (a: Int32Array, w: number) => { for (let i = w; i < a.length; i++) a[i] += a[i - w] }
// Undo the folding of signs: 0, 1, 2, 3, 4 ... -> 0, -1, 1, -2, 2 ...
const unfold = (a: Uint8Array | Uint16Array | Uint32Array) => { for (let i = 0; i < a.length; i++) a[i] = a[i] >>> 1 ^ -(a[i] & 1) }
// Undo the bytes apart: all first bytes, then all second ones ... -> row by row
const together = (a: Uint8Array, rows: number) => { const out = new Uint8Array(a.length), step = a.length / rows; for (let s = 0, i = 0; s < step; s++) for (let o = s; o < out.length; o += step) out[o] = a[i++]; return out.buffer }
export function table(b: ArrayBuffer): Table {
  const v = new DataView(b), n = v.getUint32(4, true), head = JSON.parse(new TextDecoder().decode(new Uint8Array(b, 8, n))) as Record<string, [string, number, number, number, number?]>, out: Table = {}
  if (v.getUint32(0, true) !== 0x4546494c) throw new Error('not a life file')
  for (const [k, [t, wide, at, rows, how = 0]] of Object.entries(head)) {
    let data = new TYPE[t](b, 8 + n + at, wide * rows)
    if (how & 2) data = new TYPE[t](together(new Uint8Array(b, data.byteOffset, data.byteLength), rows), 0, wide * rows)
    if (how & 1) {
      if (how === 1) data = data.slice() as Column; const d = data.buffer as ArrayBuffer, n = data.BYTES_PER_ELEMENT; if (how === 3) unfold(n === 1 ? new Uint8Array(d) : n === 2 ? new Uint16Array(d) : new Uint32Array(d))
      n === 1 ? sum1(new Int8Array(d), wide) : n === 2 ? sum2(new Int16Array(d), wide) : sum4(new Int32Array(d), wide)
    }
    out[k] = { data, wide, rows }
  }
  return out
}
