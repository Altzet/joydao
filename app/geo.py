"""Страна по IP-адресу — чтобы карта Опроса доверия сразу открывалась на стране человека (18.12 просьба пользователя).
Сайт не за Cloudflare (CF-IPCountry нет), поэтому своя база: geo-whois-asn-country (CC0, sapics/ip-location-db, по данным
региональных реестров), собрана tools/geo_ip.py в app/data/geo-ip.bin.gz (~1,8 МБ).
ponytail: это страна регистрации сети — с VPN покажет страну VPN, поэтому только подсказка: человек всегда может сменить.
Обновлять раз в полгода тем же скриптом."""
from __future__ import annotations

import gzip
import ipaddress
import struct
from array import array
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path

F = Path(__file__).parent / "data" / "geo-ip.bin.gz"


@lru_cache(maxsize=1)
def _db():
    d = gzip.decompress(F.read_bytes())
    n4, n6, nb = struct.unpack_from(">IIH", d)
    o = 10 + nb
    cs = d[10:o].decode().split("\n")
    s4, c4 = array("I"), bytearray()
    for s, c in struct.iter_unpack(">IB", d[o:o + 5 * n4]):
        s4.append(s)
        c4.append(c)
    o += 5 * n4
    s6, c6 = array("Q"), bytearray()
    for s, c in struct.iter_unpack(">QB", d[o:o + 9 * n6]):
        s6.append(s)
        c6.append(c)
    return cs, (s4, c4), (s6, c6)


def country(ip: str | None) -> str:
    """Код страны (UA, FI…) или "" — адрес локальный, неизвестный или кривой."""
    try:
        a = ipaddress.ip_address((ip or "").strip())
    except ValueError:
        return ""
    if a.version == 6 and a.ipv4_mapped:
        a = a.ipv4_mapped
    if not a.is_global:
        return ""
    cs, v4, v6 = _db()
    (s, c), n = (v4, int(a)) if a.version == 4 else (v6, int(a) >> 64)
    i = bisect_right(s, n) - 1
    return cs[c[i]] if i >= 0 else ""


def of(req) -> str:
    """Страна посетителя: nginx кладёт адрес в X-Real-IP (deploy/server-setup.sh)."""
    return country(req.headers.get("x-real-ip") or (req.client.host if req.client else ""))


if __name__ == "__main__":
    assert country("8.8.8.8") == "US" and country("127.0.0.1") == "" and country("bad") == ""
    print("ok", country("2001:4860:4860::8888"))
