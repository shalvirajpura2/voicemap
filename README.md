<p align="center">
  <img src="frontend/chiku.svg" width="110" alt="VoiceMap logo" />
</p>

<h1 align="center">VoiceMap</h1>

<p align="center">
  <b>A map you talk to. Chiku guides you through Indian roads the way a local would:<br/>
  by landmarks and flyovers, in your language, without you touching the phone.</b>
</p>

<p align="center">
  <a href="https://voicemap-43f9.onrender.com"><b>Try it live →</b></a>
  &nbsp;·&nbsp; English · हिन्दी · ગુજરાતી
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/MapLibre%20GL-396CB2?style=flat-square&logo=maplibre&logoColor=white" alt="MapLibre GL" />
  <img src="https://img.shields.io/badge/Ola%20Maps-2E7D32?style=flat-square" alt="Ola Maps" />
  <img src="https://img.shields.io/badge/OpenStreetMap-7EBC6F?style=flat-square&logo=openstreetmap&logoColor=white" alt="OpenStreetMap" />
  <img src="https://img.shields.io/badge/Sarvam%20AI-speech-F5A524?style=flat-square" alt="Sarvam AI" />
  <img src="https://img.shields.io/badge/Gemini-3.5%20Flash--Lite-8E75B2?style=flat-square&logo=googlegemini&logoColor=white" alt="Gemini" />
  <img src="https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker" />
</p>

<p align="center">
  <img src="assets/screenshots/hero.png" alt="Chiku guiding a trip to ISKCON Temple, Ahmedabad: turn left in 450 m at Croma, with the route, landmarks and arrival time" />
</p>

## Contents

- [The problem](#the-problem)
- [What Chiku does](#what-chiku-does)
- [Things you can say](#things-you-can-say)
- [How it works](#how-it-works)
- [Tech stack](#tech-stack)
- [Run it yourself](#run-it-yourself)

---

## The problem

Map apps say *"turn left in 100 metres"*. Nobody in India gives directions like that. We say *"left after the petrol pump, then go under the flyover"*.

Metres are hard to judge at 40 km/h, flyovers have service roads running right beside them, and many people are more at home in Hindi or Gujarati than in English map words. So riders keep looking down at their phones, on roads where 1,77,175 people died in 2024 (MoRTH).

## What Chiku does

- **Turns by landmark:** *"after the HP petrol pump on your right, turn left"*.
- **Flyover calls:** *"go up the flyover"* or *"stay below on the service road"*, worked out from the road's real shape.
- **No wake word, no button:** the mic stays open, and Chiku works out on its own whether you were talking to it or to your passenger.
- **Lets you interrupt:** start talking and its voice drops right away, like a person pausing for you.
- **Speaks your language:** English, Hindi, Gujarati or a mix. It answers in whatever you used.
- **Goes quiet on request:** *"chup ho jao"* moves every turn into large captions on screen, and *"talk to me"* brings the voice back.
- **Fixes wrong turns:** leave the route and a new one is spoken within seconds.
- **Typing works too:** you can type a place or tap one of the options instead.

| Say it in your language | Turn by turn in Gujarati | Ride in silence | Start screen |
| --- | --- | --- | --- |
| ![Chiku offers two matches as tappable options](assets/screenshots/offer.png) | ![Gujarati turn instruction with landmark and trip panel](assets/screenshots/nav-gujarati.png) | ![Voice muted, instructions shown as large captions](assets/screenshots/silent.png) | ![Welcome screen with language choice](assets/screenshots/welcome.png) |

## Things you can say

| You say | Chiku |
| --- | --- |
| "ઇસ્કોન મંદિર લઈ જાઓ" · "take me to Kankaria" | Finds it, says how far it is, asks you to confirm |
| "sahi raste pe hoon?" · "am I going the right way?" | Checks your position against the route |
| "ketlu dur che?" · "kitna door hai?" | Distance and time left |
| "flyover upar thi ke niche thi?" | Tells you to go up or stay below |
| "koi aur nishani?" · "any other landmark?" | Gives another landmark near the next turn |
| "where am I going?" · "phir se bolo" | Your destination, or the last line again |

## How it works

<p align="center">
  <img src="assets/architecture.svg" alt="How a spoken trip flows: phone mic, speech to text, Chiku's brain, route builder, Ola Maps and OpenStreetMap, landmarks and spoken lines, navigator, voice out" />
</p>

1. Tap **Start** once. Browsers need one tap before they allow the mic and sound.
2. Say a place. Only the part where you're speaking leaves the phone, and it comes back as text.
3. Chiku finds the place, reads back the best matches, and you say "haa".
4. The route arrives with every turn already written in your language, tied to landmarks and flyovers.
5. Your GPS sets the timing: each turn is spoken once early and again just before it.

**The AI never decides a direction.** Directions, distances and landmarks all come from map data. Gemini only works out what you meant and whether you were talking to Chiku. When it isn't sure, Chiku stays quiet rather than guess.

**Every service has a backup.** If Ola Maps fails, OpenStreetMap takes over. If Sarvam fails, the browser's own voice speaks. With no API keys at all, the app still runs.

## Tech stack

| Job | Used |
| --- | --- |
| Understanding you | Keyword patterns first, then Google `gemini-3.5-flash-lite` |
| Speech to text | Sarvam `saaras:v4` |
| Chiku's voice | Sarvam `bulbul:v4-flash`, native voices for English, Hindi and Gujarati |
| Hearing you | Silero voice detection, running in the browser |
| Routes, places, map | Ola Maps, with OSRM, Photon and Nominatim as fallback |
| Landmarks and flyovers | OpenStreetMap, plus a saved snapshot of all 289 Ahmedabad flyovers |
| App | FastAPI, plain JavaScript, MapLibre GL, Docker, deployed on Render |

## Run it yourself

```bash
docker compose up --build
```

Open **http://localhost:8000**. It works without any keys, at lower quality. To add keys:

```bash
cp .env.example .env         # fill in what you have
python tools/check_keys.py   # tests each key without printing it
```

| Variable | Unlocks | Without it |
| --- | --- | --- |
| `OLA_MAPS_KEY` | Ola routing, search, nearby places, map tiles | OpenStreetMap services |
| `SARVAM_API_KEY` | Indian speech to text and native voices | The browser's speech |
| `GEMINI_API_KEY` | Free-form questions | Keyword patterns only |
| `UMAMI_WEBSITE_ID` | Anonymous trip counts (no location, no audio) | No analytics |

On a phone, the mic and GPS need HTTPS: run `cloudflared tunnel --url http://localhost:8000` and open the URL it prints.

**Tests:** `cd backend && pytest` and `node --test "frontend/js/tests/*.test.js"`.

---

<p align="center">
  <img src="frontend/chiku.svg" width="32" alt="" /><br/>
  <sub>Map data © Ola Maps and © OpenStreetMap contributors (ODbL).</sub>
</p>
