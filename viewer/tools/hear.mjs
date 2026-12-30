// How loud is the city, and what does one hear? Goes to some places, listens to each for a while and says what comes out of the page (nothing reaches the loudspeakers). About 1.5 min.
// usage: node viewer/tools/hear.mjs [--url http://localhost:5200/] [--secs 9] [--places street,fly] [--loud .5: the page's own slider; else as a new visitor has it] [--wav FOLDER]
// lufs = loudness as broadcasters count it (ITU-R BS.1770, all of it); top = loudest 0.4 s; jump = top over what lies in the middle; peak in dBFS. For comparison: television is mixed at -23 or -24, music on the web at about -14, a quiet background lies at -35 to -45.
import { mkdirSync, writeFileSync } from 'node:fs'
import { launch } from './browser.mjs'; import { turn } from './turn.mjs'
const a = process.argv.slice(2), opt = (k, d) => { const i = a.indexOf('--' + k); return i < 0 ? d : a[i + 1] }, url = opt('url', 'http://localhost:5200/'), secs = +opt('secs', 9), wav = opt('wav')
const PLACES = { // E, N, height (below 10 = above the ground), heading, hour, m/s forward, weather
  street: [491120, 5459050, 1.7, 135, 17], corner: [491235, 5459060, 1.7, 45, 13], houses: [492600, 5455200, 1.7, 200, 11], night: [492600, 5455200, 1.7, 200, 2], beach: [488600, 5458060, 1.7, 300, 15], market: [490300, 5457520, 1.7, 0, 12],
  highway: [498500, 5456150, 6, 90, 8], roofs: [491250, 5459250, 90, 150, 15], harbour: [491250, 5460700, 520, 180, 15], fly: [491250, 5460500, 200, 180, 15, 45], flylow: [491120, 5459050, 40, 135, 17, 25], rain: [491120, 5459050, 1.7, 135, 17, 0, 'rain'] }
const names = (opt('places') ?? Object.keys(PLACES).join()).split(','), b = (await turn(), await launch(['--mute-audio', '--autoplay-policy=no-user-gesture-required'])), p = await b.newPage({ viewport: { width: 960, height: 540 } })
if (opt('loud')) await p.addInitScript(v => { localStorage.setItem('sound', v); localStorage.setItem('loudness', v) }, opt('loud'))
await p.goto(url); await p.waitForFunction(() => window.van?.idle(), null, { timeout: 90000 }); await p.mouse.click(480, 200); await p.keyboard.press('KeyH')
await p.waitForFunction(() => { const s = van.layers.find(l => l?.name === 'sound')?.player; return s?.scene && s.audio.state === 'running' }, null, { timeout: 30000 })
await p.evaluate(() => { // what leaves the mixer, kept twice: as it is, and weighted as the ear does
  const s = van.layers.find(l => l?.name === 'sound').player, c = s.audio, rec = c.createScriptProcessor(4096, 4, 1), join = c.createChannelMerger(4), shelf = new BiquadFilterNode(c, { type: 'highshelf', frequency: 1500, gain: 4 }), high = new BiquadFilterNode(c, { type: 'highpass', frequency: 38, Q: .5 }), s1 = c.createChannelSplitter(2), s2 = c.createChannelSplitter(2)
  const ear = window.__ear = { on: false, raw: [], seen: [] }; s.node.connect(s1); s.node.connect(shelf).connect(high).connect(s2); for (const i of [0, 1]) { s1.connect(join, i, i); s2.connect(join, i, i + 2) } join.connect(rec).connect(c.destination)
  rec.onaudioprocess = e => { if (ear.on) ear.raw.push([0, 1, 2, 3].map(i => e.inputBuffer.getChannelData(i).slice())) }; s.scene.log = e => { if (ear.on) ear.seen.push([e.what, Math.round(e.ear)]) }; ear.node = rec
})
const out = []
for (const name of names) {
  const [e, n, up, hd, hour, go = 0, kind = 'fair'] = PLACES[name]
  const r = await p.evaluate(async ([e, n, up, hd, hour, go, kind, secs]) => {
    const v = van, wait = ms => new Promise(q => setTimeout(q, ms)), c = v.ctx.camera, x = e - 491000, z = 5456000 - n, h = hd * Math.PI / 180, ear = window.__ear; v.day.hour = hour; v.weather.set?.(kind, true)
    const set = () => { c.position.set(x, up < 10 ? (v.ctx.groundAt(x, z) ?? 0) + up : up, z); c.rotation.set(0, -h, 0, 'YXZ') }; set(); await wait(1500); const t0 = performance.now(); while (!v.idle() && performance.now() - t0 < 8000) await wait(100); set(); await wait(2500)
    let on = true, last = performance.now(); const fly = () => { const t = performance.now(), d = Math.min((t - last) / 1000, .1) * go; last = t; c.position.x += Math.sin(h) * d; c.position.z -= Math.cos(h) * d; if (on) requestAnimationFrame(fly) }; if (go) { requestAnimationFrame(fly); await wait(2500) }
    ear.raw = []; ear.seen = []; ear.on = true; await wait(secs * 1000); ear.on = false; on = false
    const rate = v.layers.find(l => l?.name === 'sound').player.audio.sampleRate, step = Math.round(rate * .1), all = [0, 1, 2, 3].map(i => { const o = new Float32Array(ear.raw.length * 4096); ear.raw.forEach((b, k) => o.set(b[i], k * 4096)); return o }), len = all[0].length, pow = []; let peak = 0
    for (let i = 0; i + step <= len; i += step) { let s = 0; for (let k = i; k < i + step; k++) { s += all[2][k] ** 2 + all[3][k] ** 2; peak = Math.max(peak, Math.abs(all[0][k]), Math.abs(all[1][k])) } pow.push(s / step) }
    const L = p => -.691 + 10 * Math.log10(p + 1e-12), mean = l => l.reduce((s, x) => s + x, 0) / l.length, win = pow.slice(3).map((_, i) => mean(pow.slice(i, i + 4))), sorted = [...win].sort((a, b) => a - b), voices = v.layers.find(l => l?.name === 'sound').player.heard
    const seen = {}; for (const [w, d] of ear.seen) { const q = seen[w] ??= [0, -99]; q[0]++; q[1] = Math.max(q[1], d) }
    let pcm = null; { const o = new Int16Array(len * 2); for (let i = 0; i < len; i++) { o[2 * i] = all[0][i] * 32767; o[2 * i + 1] = all[1][i] * 32767 } const u = new Uint8Array(o.buffer); let t = ''; for (let i = 0; i < u.length; i += 32768) t += String.fromCharCode(...u.subarray(i, i + 32768)); pcm = btoa(t) }
    return { lufs: +L(mean(pow)).toFixed(1), top: +L(sorted.at(-1)).toFixed(1), jump: +(L(sorted.at(-1)) - L(sorted[sorted.length >> 1])).toFixed(1), peak: +(20 * Math.log10(peak + 1e-6)).toFixed(1), ear_dB: Math.round(voices?.ear ?? 0), voices: voices?.voices, seen: Object.entries(seen).sort((a, b) => b[1][1] - a[1][1]).slice(0, 9).map(([k, [n, d]]) => `${k} x${n} ${d}`).join(', '), pcm, rate }
  }, [e, n, up, hd, hour, go, kind, secs])
  if (wav) { mkdirSync(wav, { recursive: true }); const d = Buffer.from(r.pcm, 'base64'), h = Buffer.alloc(44); h.write('RIFF'); h.writeUInt32LE(36 + d.length, 4); h.write('WAVEfmt ', 8); h.writeUInt32LE(16, 16); h.writeUInt16LE(1, 20); h.writeUInt16LE(2, 22); h.writeUInt32LE(r.rate, 24); h.writeUInt32LE(r.rate * 4, 28); h.writeUInt16LE(4, 32); h.writeUInt16LE(16, 34); h.write('data', 36); h.writeUInt32LE(d.length, 40); writeFileSync(`${wav}/${name}.wav`, Buffer.concat([h, d])) }
  delete r.pcm; delete r.rate; out.push({ name, ...r }); console.log(name.padEnd(9), `lufs ${String(r.lufs).padStart(6)}  top ${String(r.top).padStart(6)}  jump ${String(r.jump).padStart(5)}  peak ${String(r.peak).padStart(6)}  at the ear ${r.ear_dB} dB, ${r.voices} voices  ${r.seen}`)
}
await b.close(); process.exit()
