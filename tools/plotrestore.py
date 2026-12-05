# Вернуть участок игроку: python3 plotrestore.py <tg_id> < участок.b64 (base64 от gzip JSON участка).
# Меняет только nunu-plot в state, остальное у игрока прежнее; rev+1, чтобы устройства подтянули.
import sys, json, gzip, base64, sqlite3
uid = int(sys.argv[1]); plot = json.loads(gzip.decompress(base64.b64decode(sys.stdin.read().strip())))
c = sqlite3.connect('/opt/joydao/nunu.db', timeout=30)
d = json.loads(c.execute('SELECT data FROM state WHERE tg_id=?', (uid,)).fetchone()[0])
old = d.get('nunu-plot') or {}
d['nunu-plot'] = plot
c.execute("UPDATE state SET data=?, rev=rev+1, updated_at=datetime('now') WHERE tg_id=?", (json.dumps(d, ensure_ascii=False), uid)); c.commit()
n = lambda p: len((p.get('map') or {}).get('objs') or [])
print('было объектов:', n(old), '→ стало:', n(plot))
