import { bucket, type Header } from './data'
onmessage = async (e: MessageEvent<Header & { file: string }>) => {
  const T = bucket(e.data, await (await fetch('/tiles/trees/' + e.data.file)).arrayBuffer())
  const arrays: ArrayBufferView[] = Object.values(T).filter(a => ArrayBuffer.isView(a))
  postMessage(T, { transfer: arrays.map(a => a.buffer as ArrayBuffer) })
}
