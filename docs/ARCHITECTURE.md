# How Veygo works

## 1. The big picture

```text
 Browser (React)                          Server (FastAPI, Python)
┌───────────────────┐   POST /chat      ┌──────────────────────────────────┐
│ frontend/         │ ───────────────►  │ backend/app/api/routes.py        │
│  ChatPage         │  {session_id,     │   │                              │
│  useChatSession   │   message}        │   ▼                              │
│  api/chatApi.js   │                   │ chat/respond.py  (the pipeline)  │
│                   │ ◄───────────────  │   ├─ nlu/      understand        │
│  CarCard, panels  │  {reply, cars,    │   ├─ recommendation/  rank cars  │
│                   │   requirements,   │   ├─ answering/   write reply    │
│                   │   meta}           │   └─ llm/      call Gemini       │
└─────────┬─────────┘                   │ catalog/  data + photo paths     │
          │ <img src="/car-images/..">  └──────────────┬───────────────────┘
          ▼                                            │ reads
 frontend/public/car-images/*.webp  ◄──────────────────┘ (checks the file exists)
```

There are only **two** links between the frontend and the backend:

1. **HTTP + JSON.** The frontend sends `POST /chat` to `http://localhost:8000`
   (the address is `VITE_API_URL` in `frontend/src/config.js`). The backend
   allows that origin in `backend/app/config.py` (`CORS_ORIGINS`).
2. **Car photos.** The photos are files in `frontend/public/car-images/`. The
   backend never sends image data. It sends a *path* such as
   `/car-images/suzuki-swift.webp` in each car (`image_file`), and the browser
   loads it from the frontend server. The backend only checks that the file
   exists (`backend/app/config.py` → `CAR_IMAGES_DIR`). If a model has no local
   file, the backend sends the remote `image_url` instead and the frontend
   uses it as a fallback (`CarPhoto.jsx`).

Everything else is independent. You could replace the frontend with a mobile
app and the backend would not change.

## 2. The life of one chat message

The user types: *"I need a family car under 1.5 million with 5 seats"*.

1. **`useChatSession.js`** adds the message to the screen and calls
   `sendChatMessage()` in `api/chatApi.js`, which sends
   `POST /chat {session_id, message}`.
2. **`api/routes.py` → `chat()`** looks up the conversation state of that
   `session_id` (kept in memory in `SESSIONS`) and calls `respond()`.
3. **`chat/respond.py` → `respond()`** is the pipeline:
   1. **Detect the language** (Arabic letters → Arabic, otherwise English).
   2. **Decide the action** (`nlu/router.py`). First the free keyword rules in
      `nlu/intent_rules.py` decide: `search`, `refine`, `question`, `compare`,
      `smalltalk` or `clarify`. Only if the rules are unsure does *one* Gemini
      call decide.
   3. For a **search**: `nlu/extractor.py` asks Gemini to turn the text into a
      *requirements* dictionary (`max_price`, `min_seats`, `usage`...).
      `nlu/requirements.py` then cleans it so only valid values survive.
      For a **refine** ("make it cheaper"): `nlu/followup.py` updates the old
      requirements.
   4. **Rank the cars**: `recommendation/recommender.py` filters the dataset
      with the hard requirements and scores the rest (pure pandas, no LLM).
   5. **Write the reply** (`answering/`):
      * `facts.py` collects the exact facts (prices, comparisons, who is over
        budget). This is the *only* information Gemini may use.
      * `explain.py` asks Gemini for one short "why" sentence per car.
      * `grounding.py` checks each sentence: no invented numbers, no other
        car names, no claims the data cannot support. A bad sentence is
        dropped.
      * `render.py` writes the structure of the reply in Python (header, specs,
        over-budget note, "At a glance"). If Gemini fails, the reply is still
        complete.
   6. For a **question** ("what is the trunk of the Tucson?"):
      `answering/answer.py` finds the rows (`catalog/retrieval.py`) and either
      answers in Python or lets Gemini phrase it, with the same checks.
   7. Return the reply, the cars, the new requirements and a new state.
4. **`api/routes.py`** adds the photo fields to every car
   (`catalog/images.py`), logs the request (`api/event_log.py`) and returns
   JSON.
5. **The frontend** shows the reply bubble, the requirement chips, and one
   `CarCard` per car.

A normal message costs at most 2 Gemini calls (3 if the router is unsure).
`llm/safe_call.py` keeps the app under the free tier's 15 calls per minute and
turns network errors into a polite reply instead of a crash.

### Why the LLM is fenced in

An LLM can invent a price or a feature. This project avoids that on purpose:
Python decides every number and every comparison; Gemini only *phrases* facts
it was given; and every Gemini text is checked before the user sees it. That
is the "grounding" idea (`answering/grounding.py`).

## 3. The API (what the frontend can call)

| Endpoint          | Purpose                                                      |
| ----------------- | ------------------------------------------------------------ |
| `GET /`           | Health check                                                 |
| `POST /chat`      | `{session_id, message}` → `{reply, cars, requirements, meta}`|
| `POST /recommend` | `{requirements, top_n}` → ranked cars, no LLM                |
| `POST /compare`   | `{car_ids: [2..5 ids]}` → comparison facts, no LLM           |
| `GET /analytics`  | Usage statistics from `backend/logs/api_events.jsonl`        |

Today the website only uses `/chat`. The compare panel in the website is
built from the cars it already has. `/recommend`, `/compare` and `/analytics`
are available for tools, tests and future features. Open
http://localhost:8000/docs to try them.

A car in the response looks like this (shortened):

```json
{
  "car_id": 1, "brand": "Suzuki", "model": "Swift", "trim": "GL",
  "year": 2026, "condition": "New", "price_egp": 850000, "seats": 5,
  "fuel_consumption": 5.4, "fuel_consumption_unit": "L/100km",
  "over_budget_pct": 0.0,
  "image_file": "/car-images/suzuki-swift.webp",
  "image_url": "https://...", "image_source_url": "https://..."
}
```

## 4. Backend modules, one by one

| File | What it does |
| ---- | ------------ |
| `app/main.py` | Builds the FastAPI app, adds CORS, includes the routes, and checks at start-up that the Gemini key exists. |
| `app/config.py` | Paths (`DATA_DIR`, `CAR_IMAGES_DIR`, ...), the Gemini model name, CORS origins. Loads `backend/.env`. No other file builds a path by hand. |
| `app/api/routes.py` | The five endpoints. No business logic: validate, call, attach photos, log. |
| `app/api/schemas.py` | The request bodies (`ChatRequest`, `RecommendRequest`, `CompareRequest`). |
| `app/api/event_log.py` | Writes one JSON line per request; builds the `/analytics` summary. |
| `app/chat/respond.py` | `respond(state, message)`: the pipeline in section 2. |
| `app/chat/cli.py` | Chat in the terminal (`python -m app.chat.cli`). |
| `app/nlu/requirements.py` | The requirements schema, the allowed values, `normalize_requirements`. |
| `app/nlu/extractor.py` | Text → requirements (1 Gemini call). |
| `app/nlu/followup.py` | Old requirements + follow-up text → new requirements (1 call). |
| `app/nlu/intent_rules.py` | Free keyword rules that classify a message. |
| `app/nlu/router.py` | Uses the rules; asks Gemini only when they are unsure. |
| `app/recommendation/recommender.py` | Filters and scores the cars. Weights come from the user's "usage". |
| `app/catalog/dataset.py` | Loads `cars_clean.csv` once (`CARS`). |
| `app/catalog/retrieval.py` | Finds which car a message means ("Tucson", "التوسان", "the second one"). |
| `app/catalog/images.py` | Adds `image_file` / `image_url` to a car from `car_id_image_map.csv`. |
| `app/answering/facts.py` | Builds the facts and the best/worst highlights. |
| `app/answering/explain.py` | Gemini writes the short "why" per car; each is checked. |
| `app/answering/grounding.py` | The safety checks (numbers, car names, claims, language). |
| `app/answering/render.py` | Writes the reply layout in English or Arabic. |
| `app/answering/answer.py` | Answers questions and comparisons. |
| `app/answering/replies.py` | Fixed bilingual messages ("I need more information..."). |
| `app/llm/gemini_client.py` | Creates the Gemini client and `call_llm`. |
| `app/llm/safe_call.py` | Rate limiter, retries, never crashes. |

### Data files (`backend/data/`)

| File | What it is |
| ---- | ---------- |
| `raw/egypt_cars_dataset.csv` | The original 400-car dataset. Edit this one. |
| `processed/cars_clean.csv` | What the backend reads. Created from the raw file by `python -m scripts.prepare_data` (fixes labels, trims spaces, adds `is_ev`). |
| `images/car_id_image_map.csv` | `car_id` → photo id and source URLs. |
| `images/model_image_catalog.csv` | One row per model photo, with its source. |

### Scripts (`backend/scripts/`)

* `prepare_data.py`: rebuilds `cars_clean.csv` from the raw dataset.
* `try_recommender.py`: prints the ranking for every test case.
* `check_gemini.py`: checks that your API key works.

## 5. Frontend files, one by one

| File | What it does |
| ---- | ------------ |
| `index.html` | The only HTML page; loads fonts and `src/main.jsx`. |
| `src/main.jsx` | Mounts `<App />` and loads the CSS. |
| `src/App.jsx` | Holds the page (`home`/`chat`), language, open panel and compare selection. |
| `src/hooks/useChatSession.js` | The messages, the session id, `send()` and `startNewChat()`. Ignores replies that arrive after "New chat". |
| `src/api/chatApi.js` | `sendChatMessage()`: the one function that calls the backend. |
| `src/config.js` | `API_URL`. |
| `src/pages/HomePage.jsx` | Landing page. |
| `src/pages/ChatPage.jsx` | The conversation, suggestions, message box and side rail. |
| `src/components/CarCard.jsx` | One result card. |
| `src/components/CarDetailsPanel.jsx` | Full specs of one car. |
| `src/components/ComparePanel.jsx` | Two cars side by side. |
| `src/components/CompareTray.jsx` | The bar that shows the selected cars. |
| `src/components/ChatMessage.jsx` | One bubble + requirement chips + cards. |
| `src/components/SideRail.jsx` | "Your preferences" and guidance. |
| `src/components/CarPhoto.jsx` | Local photo, remote fallback. |
| `src/components/Header.jsx`, `Footer.jsx`, `Brand.jsx`, `Icon.jsx` | Layout pieces. |
| `src/i18n/` | English/Arabic texts and Arabic names of dataset values. |
| `src/utils/` | Number/name formatting; session storage helpers. |
| `src/styles/` | `style.css` (app), `home.css` (landing), `car-images.css` (photos). |
| `public/` | Served as-is: `hero-car.jpg`, `car-images/*.webp`. |

## 6. What changed from the old layout

| Old | New | Why |
| --- | --- | --- |
| Frontend files at the project root, backend in `backend/` | `frontend/` and `backend/` side by side | Each side has its own dependencies, config and commands. |
| `backend/main.py` (370 lines: app, routes, models, logging, analytics) | `app/main.py` + `app/api/*` | One job per file. |
| `backend/src/` (25 flat files) | `app/` with `api/ chat/ nlu/ recommendation/ catalog/ answering/ llm/` | You can find code by what it does. |
| `src/extractor.py` (client + schema + prompt) | `llm/gemini_client.py`, `nlu/requirements.py`, `nlu/extractor.py` | The API client is no longer created as a side effect of importing the extractor. |
| `df` created inside `recommender.py` | `catalog/dataset.py` (`CARS`) | Every module reads the data from one place. |
| Paths like `"data/cars_clean.csv"` relative to the current folder | Absolute paths from `config.py` | The backend works from any folder. |
| `backend/.venv`, `dist/`, `outputs/`, `work/`, logs inside the project | Removed / git-ignored | They are generated or empty. |
| `backend/.env` with a real key inside the zip | Only `.env.example` | Secrets must never be shared. |
| One 21 KB `main.jsx` | `App`, `pages/`, `components/`, `hooks/`, `api/`, `i18n/`, `utils/` | Small readable files. |
| Mixed `.env.example` (Gemini key + `VITE_API_URL`) | One per side | A frontend `.env` must never hold a secret. |
| Tests mixed with manual scripts in `src/` | `tests/`, `tests/live/`, `scripts/` | Offline tests, live tests and tools are separate. |

The behavior and the prompts were not changed. The 297 original tests still
pass (as 306 tests with the new API tests).
