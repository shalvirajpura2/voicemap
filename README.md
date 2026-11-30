<p align="center">
  <img src="frontend/icon.svg" width="96" alt="VoiceMap logo" />
</p>

<h1 align="center">VoiceMap</h1>

<p align="center">
  <b>Navigation you talk to. Chiku guides you through Indian roads the way a local would:<br/>
  by landmarks, flyovers and plain speech, in your language, without you touching the phone.</b>
</p>

<p align="center">
  English · हिन्दी · ગુજરાતી &nbsp;·&nbsp; No wake word, no button &nbsp;·&nbsp; Car, two-wheeler and walking &nbsp;·&nbsp; Works on phones
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/JavaScript-ES%20modules-F7DF1E?style=flat-square&logo=javascript&logoColor=black" alt="JavaScript" />
  <img src="https://img.shields.io/badge/MapLibre%20GL-396CB2?style=flat-square&logo=maplibre&logoColor=white" alt="MapLibre GL" />
  <img src="https://img.shields.io/badge/Ola%20Maps-2E7D32?style=flat-square" alt="Ola Maps" />
  <img src="https://img.shields.io/badge/OpenStreetMap-7EBC6F?style=flat-square&logo=openstreetmap&logoColor=white" alt="OpenStreetMap" />
  <img src="https://img.shields.io/badge/Sarvam%20AI-speech-F5A524?style=flat-square" alt="Sarvam AI" />
  <img src="https://img.shields.io/badge/Gemini-3.5%20Flash--Lite-8E75B2?style=flat-square&logo=googlegemini&logoColor=white" alt="Gemini" />
  <img src="https://img.shields.io/badge/Silero-VAD-1E1E1E?style=flat-square" alt="Silero VAD" />
  <img src="https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker" />
</p>

<p align="center">
  <img src="assets/screenshots/hero.png" alt="Chiku guiding a trip to ISKCON Temple, Ahmedabad: turn left in 450 m at Croma, with the route, landmarks and arrival time" />
</p>

---

## What it is

Say where you want to go, in English, Hindi, Gujarati or a mix of them. **Chiku**, VoiceMap's voice buddy, finds the place, checks it with you, and talks you through the trip. Instead of *"turn left in 100 metres"* you hear *"after the HP petrol pump on your right, turn left"*. Before a flyover you hear whether to go up or stay below on the service road. You can talk to Chiku at any moment, even in the middle of its sentence, the way you'd talk to someone sitting behind you.

**On the road Chiku:**

- **Listens without a wake word.** The mic stays open with on-device voice detection. One quick check decides whether you were talking to Chiku or to someone else, so passenger chatter and phone calls are left alone.
- **Lets you interrupt.** Its voice ducks the moment you speak and stops if the words were for it. Turn instructions are never skipped, even mid-conversation.
- **Points at things you can see.** Petrol pumps, temples, police chowkis, hospitals, well-known shops, on the correct side of the road and before or after the turn.
- **Knows flyovers.** "Go up the flyover" or "stay below on the service road", decided from the road's real shape, not guessed.
- **Answers like a person.** "Sahi raste pe hoon?", "ketlu dur che?", "any other landmark?", "petrol pump nearby?", "where am I going?", "who are you?". Anything it can't do gets an honest, friendly answer instead of silence.
- **Speaks your language.** It replies in the language you used and switches when you do. Hindi and Gujarati are spoken in their own scripts by native Indian voices.
- **Rides in silence when you want.** "Chup ho jao" or the speaker button turns its voice off and moves every line into large on-screen captions. "Talk to me" brings it back.
- **Fixes wrong turns on its own.** Leave the route and a new one is spoken within a few seconds.
- **Can be typed or tapped too.** Search a place, or tap one of the options Chiku reads out.

| Say it in your language | Turn by turn in Gujarati | Ride in silence | Start screen |
| --- | --- | --- | --- |
| ![Chiku offers two matches for "ઇસ્કોન મંદિર લઈ જાઓ" as tappable options](assets/screenshots/offer.png) | ![Gujarati turn instruction with landmark and trip panel](assets/screenshots/nav-gujarati.png) | ![Voice muted, instructions shown as large captions](assets/screenshots/silent.png) | ![Welcome screen with language choice](assets/screenshots/welcome.png) |

<p align="center">
  <img src="assets/screenshots/overview.png" alt="Whole-route overview from Thaltej to ISKCON Temple with start, destination and landmarks" />
  <br/><sub>See the whole trip: start, destination and every landmark on the way.</sub>
</p>

### Things you can say

| You say | Chiku |
| --- | --- |
| "ઇસ્કોન મંદિર લઈ જાઓ" · "take me to Kankaria" | Finds it, says how far it is, asks to confirm |
| "haa" · "first one" · "dusra wala" | Starts the trip |
| "sahi raste pe hoon?" · "am I going the right way?" | Checks your position against the route |
| "ketlu dur che?" · "kitna door hai?" | Distance and time left |
| "flyover upar thi ke niche thi?" | Up the flyover or stay below |
| "any other landmark?" · "koi aur nishani?" | A different landmark near the next turn |
| "petrol pump nearby?" · "ATM kahan hai?" | Places ahead on your route |
| "where am I?" · "where am I going?" | Your road and area, or your destination |
| "phir se bolo" · "kam bolo" · "chup ho jao" | Repeat, turns only, or full silence |
| "Gujarati ma bolo" · "speak English" | Switches language mid-trip |

---

## Why it's built this way

**The model never decides a direction.** A confident wrong turn is worse than an unclear map. Every direction, side, distance and landmark comes from map data and is written into fixed sentence templates in all three languages. The language model only works out what you meant and phrases small talk, and small talk is checked so it can never contain a direction or a number.

**No wake word, one call.** Saying "Hey something" every time is not how people talk on a bike. Common questions are caught by keyword patterns in code (no model, a few milliseconds). Everything else goes to one Gemini call that returns both the intent *and* whether the speech was meant for Chiku, in about 0.9 s. When unsure while you're riding, it stays quiet.

**Landmarks from open data first.** OpenStreetMap gives exact positions, so the side of the road can be computed. Ola Maps is asked only at turns where OpenStreetMap has nothing strong, which keeps paid lookups down without losing coverage.

**Flyovers ship with the app.** No maps API exposes flyover shape, and the public OpenStreetMap query servers can take 10+ seconds. So every road bridge and flyover in Ahmedabad (289 of them) is snapshotted into a 66 KB file, and up-or-below answers are instant even when those servers are down.

**The route starts building before you confirm.** While Chiku asks "shall we go?", the route for its first suggestion is already being built. By the time you say "haa" it's usually ready, about 3 seconds later.

**Keys never reach the browser.** Map tiles go through a server-side proxy that adds the Ola key and only forwards tile requests. Speech and model calls happen on the server too.

**It runs with no keys at all.** `docker compose up` works on a fresh clone with no `.env`: OpenStreetMap routing and search, the browser's own speech, and keyword-only understanding. Each key you add upgrades one part.

---

## How it works

### Architecture

<p align="center">
  <img src="assets/architecture.svg" alt="How a spoken trip flows: rider, phone mic, speech to text, Chiku's brain, route builder, Ola Maps and OpenStreetMap, landmarks and spoken lines, navigator, voice out" />
</p>

**A trip, in plain words**

1. You tap **start** once (browsers need one tap before they allow the mic and audio). After that the phone can stay in its holder.
2. You say a place. Only the part where you're speaking leaves the phone; it's turned into text in the language you used.
3. Chiku works out what you meant, finds the place near you, and reads back the best match or two.
4. You say "haa" or tap one. The route arrives with every turn already written in your language, anchored to landmarks and flyovers.
5. The phone follows your GPS, snaps you to the road and speaks each turn twice: once early, once just before it, timed to your speed.
6. Ask anything at any time. Chiku ducks its own voice, listens, answers and carries on.
7. Miss a turn and it notices within a few fixes, says so, and speaks the new route.

**Under the hood**

- **Listening:** Silero VAD (v5 model) runs in the browser. Segments under 300 ms (coughs, horns) are dropped, and so are long monologues while you're riding. While Chiku is speaking the detection threshold goes up, so its own echo doesn't trigger it, and a fuzzy match against its last lines drops any echo that leaks through.
- **Interruptions:** playback runs through a Web Audio gain node, so Chiku's voice ducks within about 50 ms of you starting to talk, then stops or comes back depending on whether you were talking to it. A priority queue makes sure turn instructions always play.
- **Language:** the reply language follows the script you spoke in, or Hinglish/Gujlish marker words when it's in English letters. A short "haa" keeps the language of the question it answers.
- **Staying on the right road:** each GPS fix is matched to a window of the route around your last position, and close calls are broken by your heading. That keeps you on a flyover instead of jumping to the service road beside it.
- **Timing:** the early call comes about 25 seconds ahead at your speed (200–800 m), the "now" call about 8 seconds ahead (60–200 m), with lower limits for walking. Turns closer than 120 m are chained ("turn left, then immediately right").
- **Off route:** three fixes more than 35 m off the road (or more if GPS is weak) trigger a reroute from where you are (the OpenStreetMap router also gets your heading, so it won't send you back behind you).
- **Weak GPS or network:** with poor accuracy Chiku says so and drops landmark claims it can't stand behind. If the network drops, the route and its lines are already on the phone and speech falls back to the browser's voice.
- **Fallbacks everywhere:** Ola → OpenStreetMap per request (also on rate limits), Sarvam → browser speech, Gemini → keyword understanding.

### Models and services

| Job | Used |
| --- | --- |
| Understanding + "was that for Chiku?" | Google `gemini-3.5-flash-lite` (JSON mode), keyword patterns first |
| Speech to text | Sarvam `saaras:v4`, auto language detection |
| Chiku's voice | Sarvam `bulbul:v4-flash`, separate native voices for English, Hindi and Gujarati |
| Voice detection | Silero VAD v5 in the browser (`@ricky0123/vad-web`) |
| Routing, place search, nearby places, map tiles | Ola Maps |
| Fallback routing and search | OSRM, Photon, Nominatim |
| Landmarks and flyovers | OpenStreetMap via Overpass, plus a bundled Ahmedabad flyover snapshot |
| Map rendering | MapLibre GL with Ola or OpenFreeMap styles |

### Repository

```
backend/app/      FastAPI: dialog (intents, answers), routing, landmarks + flyovers, spoken lines,
                  maps/ (Ola, OpenStreetMap, tile proxy), providers/ (Sarvam, Gemini)
backend/tests/    unit tests with recorded Ahmedabad routes as fixtures
frontend/         single-page app, plain ES modules, no build step
  js/audio/       mic + voice detection, "was that for me?" gate, speech queue, sounds
  js/nav/         GPS, route snapping, announcements, rerouting, trip simulator
  js/ui/          map, instruction card, search, trip panel, controls
tools/            key checker, fixture recorder, flyover snapshot builder
```

---

## Run it locally

```bash
docker compose up --build
```

Open **http://localhost:8000**. It starts and shows its main screen with no `.env` and no keys: OpenStreetMap services, the browser's own speech and keyword-only understanding. Add keys for the full experience:

```bash
cp .env.example .env         # fill in the keys you have
python tools/check_keys.py   # one tiny call per provider; prints OK / FAIL, never the keys
```

| Variable | Unlocks | Without it |
| --- | --- | --- |
| `OLA_MAPS_KEY` | Ola routing, place search, nearby places, map tiles (proxied) | OSRM, Photon, Overpass, OpenFreeMap |
| `SARVAM_API_KEY` | Indian speech to text and native voices in en / hi / gu | Browser speech recognition and voices |
| `GEMINI_API_KEY` | Free-form understanding, "was that for Chiku?", small talk | Keyword patterns only |
| `UMAMI_WEBSITE_ID` | Anonymous usage counts in [Umami](https://umami.is): visits, trips, questions asked, language. No locations, audio or words are ever sent, and do-not-track is respected | No analytics |

Every variable is listed in [.env.example](.env.example).

**On a phone:** mic and GPS need HTTPS, so open a tunnel and use the printed URL:

```bash
cloudflared tunnel --url http://localhost:8000
```

**Try a trip without moving:** the simulator drives a route for you and can act out problems.

```
http://localhost:8000/?sim=1&speed=30&scenario=normal|wrongturn|gpsdrop|netdrop
```

## Testing

```bash
cd backend && pytest                      # 465 tests: geometry, Ola + OSM parsing, landmarks and sides,
                                          # flyover up/below, every spoken line in 3 languages, dialog
node --test "frontend/js/tests/*.test.js" # 42 tests: snapping, announcement timing, rerouting,
                                          # echo guard, speech queue, simulator scenarios
```

---

<p align="center">
  <img src="frontend/icon.svg" width="28" alt="" /><br/>
  <sub>Map data © Ola Maps and © OpenStreetMap contributors (ODbL).</sub>
</p>
