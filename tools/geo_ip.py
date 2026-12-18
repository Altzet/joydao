"""Собирает app/data/geo-ip.bin.gz — страна по IP для app/geo.py — из пакета geo-whois-asn-country (CC0, github.com/sapics/ip-location-db).

    npm pack @ip-location-db/geo-whois-asn-country && tar xzf ip-location-db-geo-whois-asn-country-*.tgz
    python3 tools/geo_ip.py package app/data/geo-ip.bin.gz

Формат: >II (число диапазонов v4, v6) >H (длина списка стран) страны через \\n; затем v4 — >IB (начало, № страны),
v6 — >QB (верхние 64 бита начала, № страны). Соседние диапазоны одной страны слиты, дыры — страна "".
"""
import csv
import gzip
import struct
import sys
from pathlib import Path


def ranges(f: Path, shift: int) -> list[tuple[int, str]]:
    out, end = [], None
    for a, b, c in csv.reader(f.open()):
        a, b = int(a) >> shift, int(b) >> shift
        if end is not None and a > end + 1:
            out.append((end + 1, ""))
        out.append((a, c))
        end = b
    out.append((end + 1, ""))
    r = []
    for s, c in out:
        if r and r[-1][0] == s:
            r[-1] = (s, c)
        elif not r or r[-1][1] != c:
            r.append((s, c))
    return r


def main(src: str, dst: str) -> None:
    p = Path(src)
    v4 = ranges(p / "geo-whois-asn-country-ipv4-num.csv", 0)
    v6 = ranges(p / "geo-whois-asn-country-ipv6-num.csv", 64)
    cs = sorted({c for _, c in v4 + v6})
    blob = "\n".join(cs).encode()
    data = (struct.pack(">IIH", len(v4), len(v6), len(blob)) + blob
            + b"".join(struct.pack(">IB", s, cs.index(c)) for s, c in v4) + b"".join(struct.pack(">QB", s, cs.index(c)) for s, c in v6))
    Path(dst).write_bytes(gzip.compress(data, 9, mtime=0))
    print(f"{dst}: v4 {len(v4)}, v6 {len(v6)}, стран {len(cs)}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
