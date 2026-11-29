# VoiceMap

Voice-first navigation for Indian roads. Say where you want to go, and **Chiku**, your voice buddy, talks you through the trip the way a local would: *"after the HP petrol pump on your right, turn left"*, *"stay below, don't take the flyover"*. Ask anything along the way just by talking. There's no button and no wake word. Chiku speaks **English, Hindi and Gujarati**.

![how a spoken trip flows](assets/architecture.svg)

## What it does

- **Talk, don't tap.** The mic stays open with on-device voice detection. One Gemini call decides what you meant *and* whether you were talking to Chiku at all, so passenger chatter and phone calls are ignored.
- **Interrupt like you would a person.** Chiku's voice ducks the moment you speak and stops if you were talking to it. Turn instructions are never skipped.
- **Landmark-first directions.** Every turn is anchored to something you can see: petrol pumps, temples, police chowkis, shops.
- **Flyover or service road.** Before each flyover Chiku tells you whether to go up or stay below.
- **Ask anything on the way.** *"sahi raste pe hoon?"*, *"ketlu dur che?"*, *"any other landmark?"*, *"petrol pump nearby?"*, *"where am I going?"*
- **Ride in silence.** Say *"chup ho jao"* or tap the speaker and everything moves to on-screen captions. *"talk to me"* brings Chiku back.
- **Type or tap if you prefer.** Search a destination, or pick one of the places Chiku offers.
- **Reroutes on its own.** Miss a turn and a new route is spoken within a few seconds.

The language model never decides a direction, distance or landmark. Those always come from map data, and the model only words them.

## Run

```bash
docker compose up --build
```

Open http://localhost:8000. The app starts and shows its main screen **without any `.env` or keys**. In that mode it uses OpenStreetMap services, the browser's own speech, and keyword-only intents.

For the full experience, add keys:

```bash
cp .env.example .env         # then fill in the values
python tools/check_keys.py   # one tiny call per provider, prints OK/FAIL, never prints keys
```

| Variable | Used for | Without it |
|---|---|---|
| `OLA_MAPS_KEY` | Routing, place search, landmarks, reverse geocode, map tiles (proxied, never sent to the browser) | OSRM, Photon, Overpass, OpenFreeMap |
| `SARVAM_API_KEY` | Speech-to-text and text-to-speech in en/hi/gu | Browser Web Speech + speechSynthesis |
| `GEMINI_API_KEY` | Intent, "was that for Chiku?" check, small talk | Keyword intents and template sentences |

All variables are listed in [.env.example](.env.example).

## On a phone

Mic and GPS need HTTPS:

```bash
cloudflared tunnel --url http://localhost:8000
```

Open the printed `https://…trycloudflare.com` URL and tap **start** once.

## Try a trip without driving

`http://localhost:8000/?sim=1&speed=30&scenario=normal|wrongturn|gpsdrop|netdrop`

## Stack

FastAPI · MapLibre GL · Silero VAD · Ola Maps · OpenStreetMap (OSRM, Photon, Overpass) · Sarvam (saaras:v4, bulbul:v4-flash) · Gemini 3.5 Flash-Lite

## Tests

```bash
cd backend && pytest
node --test "frontend/js/tests/*.test.js"
```

Map data © Ola Maps and © OpenStreetMap contributors.
