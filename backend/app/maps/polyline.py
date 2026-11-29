"""Decode encoded polylines (precision 5). Owner: agent A."""


def decode(encoded: str, precision: int = 5) -> list:
    """-> [(lat, lon)]"""
    out, vals, lat, lon, f = [], [], 0, 0, 10 ** precision
    shift = acc = 0
    for ch in encoded:
        b = ord(ch) - 63
        acc |= (b & 0x1F) << shift
        shift += 5
        if b < 0x20:
            vals.append(~(acc >> 1) if acc & 1 else acc >> 1)
            shift = acc = 0
    for i in range(0, len(vals) - 1, 2):
        lat += vals[i]
        lon += vals[i + 1]
        out.append((lat / f, lon / f))
    return out
