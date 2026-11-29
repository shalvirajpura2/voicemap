"""Snapshot a city's road bridges/flyovers from OSM so flyover answers work when public overpass is slow.

Usage: python tools/snapshot_bridges.py ahmedabad 22.95,72.45,23.13,72.70
Writes backend/app/data/bridges_<city>.json  (data © OpenStreetMap contributors, ODbL)
"""
import json
import pathlib
import sys
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
           "https://overpass.private.coffee/api/interpreter"]
ROADS = "motorway|trunk|primary|secondary|tertiary|motorway_link|trunk_link|primary_link|secondary_link"

city, bbox = sys.argv[1], sys.argv[2]
s, w, n, e = bbox.split(",")
q = f'[out:json][timeout:180];way({s},{w},{n},{e})[highway~"^({ROADS})$"][bridge=yes];out geom tags;'
for url in MIRRORS:
    try:
        req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": q}).encode(),
                                     headers={"User-Agent": "VoiceMap-prototype/0.1"})
        data = json.load(urllib.request.urlopen(req, timeout=200))
        break
    except Exception as ex:
        print("mirror failed", url, ex)
else:
    raise SystemExit("all overpass mirrors failed")

ways = [{"id": el["id"], "name": el.get("tags", {}).get("name", ""), "highway": el["tags"]["highway"],
         "geometry": [(round(g["lat"], 6), round(g["lon"], 6)) for g in el["geometry"]]}
        for el in data["elements"] if el["type"] == "way" and "geometry" in el]
out = ROOT / "backend" / "app" / "data" / f"bridges_{city}.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(ways, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
named = sorted({w["name"] for w in ways if w["name"]})
print(f"{len(ways)} bridge ways, {len(named)} named, {out.stat().st_size // 1024} KB")
print(", ".join(named[:25]))
