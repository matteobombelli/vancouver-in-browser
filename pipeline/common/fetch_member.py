"""Fetch single members out of the Metro Vancouver zips with HTTP range reads.
usage: fetch_member.py lidar|ortho OUTDIR NAME [NAME...]   (names without extension)"""
import sys, struct, urllib.request, zlib, pathlib
ITEM = {'lidar': ('ebadc167ec38483ab6407f55b90b3415', ('.las',)), 'ortho': ('91c108a6774344a99addf48ed506288f', ('.sid', '.sdw'))}
def rng(item, a, b):
    url = f'https://www.arcgis.com/sharing/rest/content/items/{item}/data'
    return urllib.request.urlopen(urllib.request.Request(url, headers={'Range': f'bytes={a}-{b}' if a >= 0 else f'bytes={a}'}), timeout=60)
def listing(item):
    r = urllib.request.urlopen(urllib.request.Request(f'https://www.arcgis.com/sharing/rest/content/items/{item}/data', headers={'Range': 'bytes=-300000'}), timeout=60)
    t = r.read(); total = int(r.headers['Content-Range'].split('/')[1])
    i = t.rfind(b'PK\x06\x06')
    size, off = struct.unpack('<QQ', t[i+40:i+56]) if i >= 0 else struct.unpack('<II', t[t.rfind(b'PK\x05\x06')+12:][:8])
    cd, p = t[off-(total-len(t)):], 0
    while cd[p:p+4] == b'PK\x01\x02':
        cs, us = struct.unpack('<II', cd[p+20:p+28]); n, e, c = struct.unpack('<HHH', cd[p+28:p+34]); lo, = struct.unpack('<I', cd[p+42:p+46])
        ex, q = cd[p+46+n:p+46+n+e], 0
        while q + 4 <= len(ex):
            tag, ln = struct.unpack('<HH', ex[q:q+4]); body = ex[q+4:q+4+ln]; q += 4 + ln
            if tag == 1:
                v = [struct.unpack('<Q', body[k:k+8])[0] for k in range(0, len(body)//8*8, 8)]
                if us == 0xffffffff: us = v.pop(0)
                if cs == 0xffffffff: cs = v.pop(0)
                if lo == 0xffffffff: lo = v.pop(0)
        yield cd[p+46:p+46+n].decode(), cs, us, lo
        p += 46 + n + e + c
def fetch(item, name, cs, us, lo, out):
    h = rng(item, lo, lo+29).read(); n, e = struct.unpack('<HH', h[26:30]); a = lo+30+n+e
    d = zlib.decompressobj(-15); r = rng(item, a, a+cs-1); done = 0
    with open(out, 'wb') as f:
        while b := r.read(1 << 20): x = d.decompress(b); done += len(x); f.write(x)
        x = d.flush(); done += len(x); f.write(x)
    assert done == us, (name, done, us)
    print(name, f'{us/1e6:.0f} MB ok', flush=True)
if __name__ == '__main__':
    item, exts = ITEM[sys.argv[1]]; out = pathlib.Path(sys.argv[2]); want = {n+x for n in sys.argv[3:] for x in exts}
    hit = [m for m in listing(item) if pathlib.PurePath(m[0]).name in want]
    assert len(hit) == len(want), (want, hit)
    for m in hit: fetch(item, *m, out/pathlib.PurePath(m[0]).name)
