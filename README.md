# Veygo Car Advisor

A chatbot that recommends cars for the Egyptian market. You describe what you
need in English or Arabic ("a family car under 1.5 million with 5 seats"), and
the app finds matching cars, explains why, and lets you compare them.

* **Frontend:** React + Vite (`frontend/`), the website the user sees.
* **Backend:** FastAPI + pandas + Google Gemini (`backend/`), the "brain".
* **Data:** a 400-car dataset and a photo for every car.

## Folder map

```text
veygo-car-advisor/
├── README.md                  this file
├── docs/
│   ├── ARCHITECTURE.md        how every part works and how they connect
│   └── images/                contact sheet of all car photos
│
├── backend/                   the API (Python)
│   ├── app/                   all backend code, grouped by job (see below)
│   ├── data/                  raw dataset, cleaned dataset, photo map
│   ├── scripts/               small tools you run by hand
│   ├── tests/                 automated tests (+ tests/live that need Gemini)
│   ├── logs/                  request log written at run time
│   ├── .env                   hidden for security 
│   └── requirements.txt       Python packages
│
└── frontend/                  the website (JavaScript)
    ├── src/                   all frontend code (see below)
    ├── public/                files served as-is: hero image + car photos
    ├── index.html             the single HTML page
    ├── package.json           npm packages and commands
    └── vite.config.js         build tool settings
```

Inside `backend/app/`:

| Folder / file       | Job                                                             |
| ------------------- | --------------------------------------------------------------- |
| `main.py`           | Creates the FastAPI app and plugs everything in                 |
| `config.py`         | Every path and setting in one place                             |
| `api/`              | The HTTP endpoints, request models and request logging          |
| `chat/`             | `respond.py`: the pipeline that handles one chat message        |
| `nlu/`              | Understanding the user: intent rules, router, requirements      |
| `recommendation/`   | `recommender.py`: filters and scores the cars                   |
| `catalog/`          | The car data: dataset, name lookup, photo paths                 |
| `answering/`        | Writing the reply: facts, explanations, safety checks, texts    |
| `llm/`              | The only code that calls Gemini (with rate limiting)            |

Inside `frontend/src/`:

| Folder / file  | Job                                                              |
| -------------- | ---------------------------------------------------------------- |
| `main.jsx`     | Starts React and loads the styles                                |
| `App.jsx`      | Top-level state: page, language, open panels                     |
| `pages/`       | `HomePage` (landing) and `ChatPage` (the assistant)              |
| `components/`  | Reusable pieces: car card, panels, header, footer, chips...      |
| `hooks/`       | `useChatSession`: the conversation state and the API call        |
| `api/`         | `chatApi.js`: the only code that calls the backend               |
| `i18n/`        | English and Arabic texts                                         |
| `utils/`       | Formatting helpers and session storage                           |
| `styles/`      | CSS                                                              |

Read `docs/ARCHITECTURE.md` for the full explanation.

## Run it (Windows PowerShell)

You need Python 3.12+, Node.js 18+ and a free
[Gemini API key](https://aistudio.google.com/apikey).

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# run backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Check it: http://localhost:8000/docs

### 2. Frontend (a second terminal)

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Open http://localhost:5173. The frontend talks to `http://localhost:8000`; to
change that, copy `frontend/.env.example` to `frontend/.env`.

On macOS / Linux use `source .venv/bin/activate`, `python -m uvicorn ...` and
`npm` instead.

## Test it

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -t . -p "test_*.py"
```

The 306 offline tests do not call Gemini and need no API key. The scripts in
`backend/tests/live/` use the real Gemini API (see the first lines of each).

## Code style

* Python follows the Google Python Style Guide: 80 columns, docstrings with
  `Args:` / `Returns:`, imports of modules (not functions), `black -l 80`,
  checked with `pylint` (`backend/pyproject.toml`).
* JavaScript follows the Google JavaScript Style Guide: JSDoc comments,
  single quotes, semicolons, 2 spaces, formatted with Prettier
  (`npm run format`).

## About the car photos

The photos are representative of each model and can differ from the exact
year, trim or color. The source page of every photo is saved in
`backend/data/images/model_image_catalog.csv`. Check each source's reuse terms
before publishing the app commercially.
