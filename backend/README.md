# Car Advisor backend

FastAPI service for the Veygo car advisor. See `../README.md` for how to run
the whole project and `../docs/ARCHITECTURE.md` for how it works.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000   # run
.\.venv\Scripts\python.exe -m unittest discover -s tests -t . -p "test_*.py"  # test
.\.venv\Scripts\python.exe -m scripts.prepare_data     # rebuild cars_clean.csv
.\.venv\Scripts\python.exe -m app.chat.cli --debug     # chat in the terminal
.\.venv\Scripts\python.exe -m black -l 80 app tests scripts   # format
.\.venv\Scripts\python.exe -m pylint app scripts --rcfile pyproject.toml     # lint
```

Always run these from the `backend/` folder. Run a single Uvicorn worker: the
conversation sessions and the Gemini rate limiter live in process memory.
