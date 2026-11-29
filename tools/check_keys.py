"""One tiny call per provider -> OK/FAIL. Never prints key values.

Run from repo root:  python tools/check_keys.py
"""
import json
import pathlib
import sys
import urllib.error
import urllib.request
import uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))
from app import config  # noqa: E402  (loads .env)


def call(url, headers=None, body=None, method=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        **({"Content-Type": "application/json"} if data else {}), **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:200]
    except Exception as e:  # network errors
        return "ERR", str(e).encode()[:200]


def report(name, ok, note=""):
    print(f"{'OK  ' if ok else 'FAIL'} {name} {note}")
    return ok


results = []
if config.OLA_MAPS_KEY:
    st, _ = call(f"https://api.olamaps.io/places/v1/reverse-geocode?latlng=23.03,72.507&api_key={config.OLA_MAPS_KEY}",
                 {"X-Request-Id": str(uuid.uuid4())})
    results.append(report("OLA_MAPS_KEY", st == 200, f"(HTTP {st})"))
else:
    print("SKIP OLA_MAPS_KEY not set -> OSM fallback")

if config.SARVAM_API_KEY:
    st, _ = call("https://api.sarvam.ai/text-to-speech", {"api-subscription-key": config.SARVAM_API_KEY},
                 {"text": "ok", "target_language_code": "hi-IN"}, "POST")
    results.append(report("SARVAM_API_KEY", st == 200, f"(HTTP {st})"))
else:
    print("SKIP SARVAM_API_KEY not set -> browser speech")

if config.GEMINI_API_KEY:
    st, body = call(f"https://generativelanguage.googleapis.com/v1beta/models?key={config.GEMINI_API_KEY}&pageSize=200")
    ok = st == 200
    note = f"(HTTP {st})"
    if ok:
        names = [m["name"].split("/")[-1] for m in json.loads(body).get("models", [])]
        pinned = config.GEMINI_MODEL in names
        flash = sorted(n for n in names if "flash" in n)[-5:]
        note += f" pinned model {config.GEMINI_MODEL}: {'available' if pinned else 'MISSING'}; flash models: {flash}"
        ok = pinned
    results.append(report("GEMINI_API_KEY", ok, note))
else:
    print("SKIP GEMINI_API_KEY not set -> keyword intents only")

sys.exit(0 if all(results) else 1)
