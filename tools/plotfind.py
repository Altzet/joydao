# Ищет в файле базы nunu.db старые версии участков (nunu-plot) в освобождённых страницах. Только читает.
import sys, json, os, hashlib
db = open(sys.argv[1], 'rb').read(); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
ps = int.from_bytes(db[16:18], 'big'); ps = 65536 if ps == 1 else ps
npg = len(db) // ps; pg = lambda n: db[(n-1)*ps:n*ps]
def obj(buf):
    if not buf.startswith(b'{'): return None
    d = 0; s = False; e = False
    for i, ch in enumerate(buf):
        if s:
            if e: e = False
            elif ch == 92: e = True
            elif ch == 34: s = False
        elif ch == 34: s = True
        elif ch == 123: d += 1
        elif ch == 125:
            d -= 1
            if d == 0: return buf[:i+1]
    return None
KEY = b'"nunu-plot": '; seen = set(); found = []
for n in range(1, npg+1):
    p = pg(n); i = p.find(KEY)
    while i >= 0:
        for mode in ('chain', 'next'):
            buf = p[i+len(KEY):]; cur = n
            for _ in range(200):
                o = obj(buf)
                if o: break
                nx = int.from_bytes(pg(cur)[:4], 'big') if mode == 'chain' else cur+1
                if not (1 <= nx <= npg): break
                buf += pg(nx)[4:]; cur = nx
            o = obj(buf)
            if not o: continue
            try: j = json.loads(o)
            except Exception: continue
            h = hashlib.md5(o).hexdigest()[:8]
            if h in seen or len(o) < 200: continue
            seen.add(h); f = f'{out}/plot-{len(found)+1:02d}-{h}.json'; open(f, 'wb').write(o)
            found.append((len(o), f, sorted(j)[:8], (j.get('pname') or ''), len(j.get('alt') or [])))
            break
        i = p.find(KEY, i+1)
for x in sorted(found, reverse=True): print(x[0], 'байт', x[1], 'проектов:', 1+x[4], x[3], ' '.join(x[2]))
print('найдено:', len(found))
