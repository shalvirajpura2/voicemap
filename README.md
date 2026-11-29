# VoiceMap

A voice-first navigation prototype for India. You say where you want to go, and it talks you through the journey using landmarks ("after the petrol pump on your right, turn left"). It also tells you whether to take a flyover or stay below. You can ask questions at any time, just by talking, with no button and no wake word. It speaks **English, Hindi and Gujarati**.

Built for *Build for Bharat*, Round 2. The full design and contracts are in [PLAN.md](PLAN.md).

## Run

```bash
docker compose up --build
```

Open http://localhost:8000. The app starts and shows its main screen **without any `.env` or keys**. In that mode it uses OpenStreetMap services, the browser's own speech, and keyword-only intents.

For the full experience, add keys:

```bash
cp .env.example .env    # then fill in the values
python tools/check_keys.py   # one tiny call per provider, prints OK/FAIL, never prints keys
```

| Variable | Used for | Without it |
|---|---|---|
| `OLA_MAPS_KEY` | Routing, place search, landmarks, reverse geocode, map tiles (proxied, never sent to the browser) | OSRM, Photon, Overpass, OpenFreeMap |
| `SARVAM_API_KEY` | Speech-to-text and text-to-speech in en/hi/gu | Browser Web Speech + speechSynthesis |
| `GEMINI_API_KEY` | Intent and "was that meant for me?" check, natural phrasing | Keyword intents and template sentences |

All variables are listed in [.env.example](.env.example).

## Use it on a phone (HTTPS needed for mic + GPS)

```bash
cloudflared tunnel --url http://localhost:8000
```

Open the printed `https://…trycloudflare.com` URL on the phone and tap **Start** once.

## Simulator (no driving needed)

`http://localhost:8000/?sim=1&speed=30&noise=5&scenario=normal|wrongturn|gpsdrop|netdrop`

## Tests

```bash
cd backend && pytest
node --test "frontend/js/tests/*.test.js"
```

## Architecture

```
Browser: MapLibre map · Silero VAD (mic) · speaker queue · GPS/simulator · nav engine
   │  speech segments, lat/lon
   ▼
FastAPI backend
   ├─ /api/route    Ola Directions (→ OSRM) + landmarks (Ola Nearby + Overpass) + flyovers (Overpass)
   ├─ /api/turn     intent + addressee check (fast path → Gemini) → deterministic answers
   ├─ /api/stt|tts  Sarvam
   └─ /api/map/*    Ola style + tile proxy (key stays server-side)
```

The LLM never decides a direction, distance or landmark. Those always come from map data. The LLM only words them.

Map data © Ola Maps and © OpenStreetMap contributors.
