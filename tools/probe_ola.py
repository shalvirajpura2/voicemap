"""One real call per Ola Maps endpoint -> raw JSON fixtures. Never prints the key.

Run from repo root:  python tools/probe_ola.py
"""
import json
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "backend" / "tests" / "fixtures"
BASE = "https://api.olamaps.io"
# Thaltej Cross Roads -> Shivranjani Cross Roads, Ahmedabad (SG Highway + flyovers)
ORIGIN, DEST = "23.0497,72.5117", "23.0237,72.5302"


def env():
    vals = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip("\"'")
    return vals


KEY = env().get("OLA_MAPS_KEY", "")


def call(name, path, params, method="GET"):
    q = urllib.parse.urlencode({**params, "api_key": KEY})
    req = urllib.request.Request(f"{BASE}{path}?{q}", method=method,
                                 headers={"X-Request-Id": str(uuid.uuid4())})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            status, body = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, body = e.code, e.read()
    try:
        data = json.loads(body)
    except ValueError:
        data = {"_raw": body[:500].decode("utf-8", "replace")}
    if status == 200:
        (OUT / f"ola_{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{status}  {name}")
    return status, data


if __name__ == "__main__":
    if not KEY:
        sys.exit("OLA_MAPS_KEY not set")
    OUT.mkdir(parents=True, exist_ok=True)
    for mode in ["driving", "bike", "two_wheeler", "walking"]:
        call(f"directions_{mode}", "/routing/v1/directions",
             {"origin": ORIGIN, "destination": DEST, "mode": mode, "language": "en",
              "steps": "true", "overview": "full"}, "POST")
    call("directions_gu", "/routing/v1/directions",
         {"origin": ORIGIN, "destination": DEST, "mode": "driving", "language": "gu",
          "steps": "true", "overview": "full"}, "POST")
    call("nearby_single", "/places/v1/nearbysearch",
         {"layers": "venue", "types": "petrol_pump", "location": ORIGIN, "radius": 500, "limit": 10})
    call("nearby_multi", "/places/v1/nearbysearch",
         {"layers": "venue", "types": "petrol_pump,hospital,temple,bank", "location": ORIGIN,
          "radius": 300, "limit": 10, "language": "hi"})
    call("nearby_any", "/places/v1/nearbysearch",
         {"layers": "venue", "location": ORIGIN, "radius": 80, "limit": 10})
    call("textsearch", "/places/v1/textsearch",
         {"input": "ISKCON Temple Ahmedabad", "location": ORIGIN, "radius": 30000})
    call("autocomplete", "/places/v1/autocomplete",
         {"input": "iskcon mandir", "location": ORIGIN, "language": "gu"})
    call("reverse_hi", "/places/v1/reverse-geocode", {"latlng": ORIGIN, "language": "hi"})
    call("styles", "/tiles/vector/v1/styles.json", {})
