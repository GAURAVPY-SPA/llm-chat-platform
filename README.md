# LLM Demo: a Python + Flask + Gemini chat app

A small web app where you ask questions to Google Gemini, attach files, and continue
the conversation with follow-up questions. Past chats are saved and shown in a
sidebar.

This README is written for **learning**. It explains how to run the app, how the code is
organised, and what each part does, step by step.

---

## Table of contents

1. [What the app does](#1-what-the-app-does)
2. [Quick start](#2-quick-start)
3. [Configuration (.env)](#3-configuration-env)
4. [Project structure](#4-project-structure)
5. [Architecture](#5-architecture)
6. [What happens when you click Send](#6-what-happens-when-you-click-send)
7. [File-by-file guide](#7-file-by-file-guide)
8. [Key concepts to learn](#8-key-concepts-to-learn)
9. [Coming from PHP? A comparison](#9-coming-from-php-a-comparison)
10. [Troubleshooting](#10-troubleshooting)
11. [Exercises to practise](#11-exercises-to-practise)

---

## 1. What the app does

| Feature | Description |
|---|---|
| Ask questions | Type in the search box; Gemini answers. |
| Follow-up questions | The answer page turns into a chat. Follow-ups remember earlier turns. |
| Attach files | Images, PDF, Word/Excel/PowerPoint, and text/code files (drag & drop or paste too). |
| Formatted answers | Markdown in answers (bold, lists, tables, code) is shown nicely. |
| Chat history | Saved in a local SQLite database. Hidden sidebar with search, delete, clear all. |
| Friendly errors | Invalid API key, rate limits, busy model and timeouts show clear messages. |

---

## 2. Quick start

You need **Python 3.10+** (this project was built with Python 3.14) and a
**Gemini API key** from <https://aistudio.google.com/apikey>.

```bash
# 1. Go to the project folder
cd d:/wamp64/www/llm-api-demo

# 2. Create a virtual environment (only once)
python -m venv .venv

# 3. Activate it
.venv\Scripts\activate          # Windows (cmd / PowerShell)
source .venv/Scripts/activate   # Windows Git Bash
# source .venv/bin/activate     # macOS / Linux

# 4. Install the packages
pip install -r requirements.txt

# 5. Create your .env file and put your key in it
copy .env.example .env          # Windows  (cp on macOS / Linux)

# 6. Run the app
python main.py
```

Open **<http://127.0.0.1:5050>** in your browser.

> **Important:** this is a Python app. Apache/WAMP does **not** run it, so
> `http://localhost/llm-api-demo/main.py` will not work. Python runs its own small web
> server on port 5050, and the terminal must stay open while you use the app.
> Press `Ctrl+C` to stop it.

---

## 3. Configuration (.env)

All settings are read from the `.env` file in the project root. Only `AI_API_KEY` is
required; everything else has a default.

| Variable | Default | What it does |
|---|---|---|
| `AI_API_KEY` | (required) | Your Gemini API key. `GEMINI_API_KEY` also works. |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Which Gemini model answers. |
| `GEMINI_TIMEOUT_MS` | `60000` | How long to wait for one answer (milliseconds). |
| `GEMINI_RETRY_ATTEMPTS` | `2` | Attempts per question (1 = no retry). |
| `MAX_UPLOAD_MB` | `20` | Total size limit for attached files per question. |
| `MAX_FILES` | `5` | Maximum number of attached files per question. |
| `HISTORY_LIMIT` | `50` | How many chats the sidebar shows. |
| `PORT` | `5050` | Port of the local web server. |
| `FLASK_DEBUG` | `1` | `1` = debug mode (auto-reload, detailed errors). Use `0` in production. |

**Never commit `.env`**: it contains your secret key. `.gitignore` already excludes it.
Share `.env.example` instead.

In debug mode, saving `.env` restarts the server automatically so new values are used.

---

## 4. Project structure

```
llm-api-demo/
├── main.py                    # Entry point: python main.py
├── requirements.txt           # Python packages (like composer.json / package.json)
├── .env                       # Your secret settings (NOT in git)
├── .env.example               # Template showing which settings exist
├── .gitignore                 # Files git should ignore (.env, .venv, instance/ ...)
│
├── app/                       # The application package
│   ├── __init__.py            # create_app(): builds and wires the Flask app
│   ├── config.py              # Reads settings from .env
│   ├── routes.py              # URLs → Python functions (the "controller")
│   │
│   ├── services/              # Business logic, no web code here
│   │   ├── __init__.py        # Makes the services importable as one package
│   │   ├── gemini.py          # Talks to the Gemini API
│   │   ├── history.py         # Saves / loads chats in SQLite
│   │   └── attachments.py     # Checks uploaded files, converts them for Gemini
│   │
│   ├── templates/
│   │   └── index.html         # The page (Jinja2 template = HTML + {{ variables }})
│   │
│   └── static/                # Files sent to the browser as-is
│       ├── css/style.css      # Design, light + dark theme
│       └── js/app.js          # Browser behaviour (sidebar, attachments, Enter to send…)
│
├── instance/                  # Created automatically; holds history.db (NOT in git)
├── .venv/                     # Virtual environment with installed packages (NOT in git)
└── 1main.py                   # Separate experiment with the OpenAI API (not used by the app)
```

---

## 5. Architecture

The app follows a simple **layered architecture**. Each layer has one job and only
talks to the layer below it.

```
 ┌──────────────────────────────────────────────────────────────────┐
 │  BROWSER                                                         │
 │  templates/index.html  +  static/css/style.css  +  static/js/app.js │
 │  (what you see, and what happens when you click)                 │
 └───────────────────────────────┬──────────────────────────────────┘
                                 │  HTTP  (GET /, POST /, ...)
 ┌───────────────────────────────▼──────────────────────────────────┐
 │  WEB LAYER: app/routes.py                                        │
 │  Reads the form, validates input, calls services,                │
 │  chooses the response (render page / redirect / error message).  │
 └──────────────┬────────────────────┬─────────────────────┬────────┘
                │                    │                     │
 ┌──────────────▼───────┐ ┌──────────▼─────────┐ ┌─────────▼──────────┐
 │  SERVICE LAYER       │ │                    │ │                    │
 │  attachments.py      │ │  gemini.py         │ │  history.py        │
 │  file → content block│ │  ask Gemini        │ │  save / load chats │
 └──────────────────────┘ └──────────┬─────────┘ └─────────┬──────────┘
                                     │                     │
 ┌───────────────────────────────────▼───┐   ┌─────────────▼──────────┐
 │  EXTERNAL: Google Gemini API          │   │  STORAGE: SQLite file  │
 │  (google-genai SDK, internet)         │   │  instance/history.db   │
 └───────────────────────────────────────┘   └────────────────────────┘

  Wiring:  main.py → create_app() in app/__init__.py
           reads config.py (.env) → creates the services → registers routes
```

### Why split it like this?

| Layer | Knows about | Does NOT know about |
|---|---|---|
| **Templates / static** | How things look in the browser | Python, Gemini, the database |
| **routes.py** | HTTP: forms, URLs, redirects, status codes | How Gemini or SQLite work inside |
| **services/** | Gemini, SQLite, file formats | Flask, HTML, HTTP requests |
| **config.py** | Environment variables | Everything else |

The benefits:

- **Easy to change one thing.** To switch from Gemini to OpenAI or Claude, you rewrite
  `services/gemini.py` only. Routes and HTML stay the same.
- **Easy to test.** Services are plain Python classes, so you can call them without
  a browser. In tests you can even replace Gemini with a fake (see Exercise 6).
- **Easy to find code.** A design change goes in `static/`, a new URL goes in
  `routes.py`, a database change goes in `history.py`.

### Design patterns used

| Pattern | Where | In one sentence |
|---|---|---|
| **Application factory** | `create_app()` in `app/__init__.py` | A function builds the app, so tests can build one with different settings. |
| **Blueprint** | `bp = Blueprint(...)` in `routes.py` | A group of routes that is plugged into the app. |
| **Service layer** | `app/services/` | Business logic lives in classes, separate from web code. |
| **Repository** | `HistoryService` | All SQL is in one class; the rest of the app calls `add()`, `conversation()`, … |
| **Post/Redirect/Get** | `ask()` in `routes.py` | After a form POST, redirect to a GET page, so refresh doesn't resend. |
| **Config object** | `Config` in `config.py` | All settings in one place, loaded from `.env`. |

---

## 6. What happens when you click Send

A full request, step by step:

```
 You type "What is Python?" and press Enter
   │
   │ 1. app.js validates (not empty, file size OK), shows "Thinking...",
   │    and the browser POSTs the form to /   (multipart/form-data)
   ▼
 routes.py  ask()
   │ 2. reads prompt, conversation_id (for follow-ups) and uploaded files
   │ 3. validates: something typed or attached? not too many files?
   │ 4. attachments.to_content_block(file) for each file
   │       image → {"type": "image", "data": base64...}
   │       pdf   → {"type": "document", ...}
   │       .txt  → {"type": "text", "text": "..."}
   │ 5. follow-up? → history.conversation(id) → last turn's interaction_id
   ▼
 gemini.py  GeminiService.ask(prompt, blocks, previous_interaction_id)
   │ 6. client.interactions.create(model=..., input=..., previous_interaction_id=...)
   │       ──── internet ────►  Google Gemini  ────► answer text + new interaction id
   ▼
 routes.py
   │ 7. history.add(question, answer, ..., interaction_id)  → saved in SQLite
   │ 8. redirect to  /?c=<conversation_id>#turn-<id>
   ▼
 Browser follows the redirect: GET /?c=1
   │ 9. index() → history.conversation(1) → render_template("index.html", turns=...)
   │ 10. app.js turns the Markdown answer into formatted HTML
   ▼
 You see the answer, and the box at the bottom says "Ask a follow-up"
```

If anything fails (invalid key, busy model, …), step 6 raises an exception.
`routes.py` catches it, turns it into a friendly message with `_friendly_error()`, and
shows the page again **with your question still in the box**.

### How follow-up memory works

Gemini's Interactions API can store a conversation on Google's side. Every answer comes
with an `interaction_id`. We save that id in the database. For a follow-up we send
`previous_interaction_id=<last id>`, and Gemini remembers everything before it,
including attached files.

If Gemini no longer has the old interaction (they are stored for a limited time), the
app falls back to sending the earlier questions and answers as plain text
(`_with_transcript()` in `gemini.py`).

---

## 7. File-by-file guide

### `main.py`: the entry point

```python
app = create_app()
app.run(debug=..., port=..., extra_files=[ENV_FILE])
```

It builds the app and starts Flask's development server. `extra_files` makes debug mode
restart when `.env` changes.

### `app/config.py`: settings

- `load_dotenv(ENV_FILE, override=True)` copies `.env` values into environment variables.
  `override=True` means `.env` always wins, so a changed key is never ignored.
- `class Config` reads each setting with `os.getenv("NAME", "default")`.

### `app/__init__.py`: the application factory

`create_app()` does the wiring:

1. creates the Flask app and loads `Config`
2. stops with an error if `AI_API_KEY` is missing
3. creates one `GeminiService` and one `HistoryService` and stores them in
   `app.extensions` so routes can use them
4. registers the routes blueprint

### `app/routes.py`: URLs and request handling

| Method + URL | Function | What it does |
|---|---|---|
| `GET /` | `index()` | Home page, or a chat when the URL has `?c=<id>` |
| `POST /` | `ask()` | Sends a question (+ files) to Gemini, saves it, redirects |
| `POST /c/<id>/delete` | `delete_conversation()` | Deletes one chat |
| `POST /history/clear` | `clear_history()` | Deletes all chats |
| (any, file too big) | `too_large()` | Shows "Attachments are too large" |

Helpers:

- `_render()` collects everything the template needs and renders `index.html`.
- `_friendly_error()` turns raw API errors into readable messages.

### `app/services/gemini.py`: talking to Gemini

- `GeminiService.__init__` creates a `genai.Client` with a timeout and a retry limit.
  Without these, the SDK retries a busy model for minutes before it gives up.
- `ask()` returns a `GeminiReply(text, interaction_id)`.
- With attachments, the input is a **list of content blocks**
  (`[{"type": "text", ...}, {"type": "image", ...}]`). Without attachments, it is a plain string.

### `app/services/history.py`: the database

One table, `history`. Each row is one **turn** (question + answer):

| Column | Meaning |
|---|---|
| `id` | Turn id |
| `conversation_id` | Groups turns into a chat (= id of the chat's first turn) |
| `prompt`, `answer` | The question and the answer |
| `model` | Which model answered |
| `attachments` | File names as a JSON list, e.g. `["report.pdf"]` (only the names, not the files) |
| `interaction_id` | Gemini's id, used for follow-ups |
| `created_at` | Date and time |

On startup it creates the table and **upgrades old databases** automatically by adding
missing columns. This is a tiny "migration".

### `app/services/attachments.py`: uploaded files

- Decides the file type from its **extension** (browsers report types unreliably).
- Images and documents are sent as **base64** data; text and code files are sent as plain text.
- Unsupported files raise `AttachmentError`, which routes.py shows as a message.

### `app/templates/index.html`: the page

A **Jinja2** template: HTML plus `{{ variable }}` and `{% if %}` / `{% for %}`.

- `{{ value }}` is **escaped automatically**, so text from users or from the AI cannot inject HTML.
- `{% macro composer(...) %}` defines the search box once and reuses it on the home
  page and in the chat view.
- It shows the **home** layout when there are no turns, and the **chat** layout otherwise.

### `app/static/js/app.js`: browser behaviour

- Renders Markdown answers with **marked**, cleaned by **DOMPurify** (prevents XSS).
- Auto-growing textarea; **Enter** sends, **Shift+Enter** makes a new line.
- Attachments: picker, drag & drop, paste, chips with ×, size/count checks.
- Shows the "Thinking..." placeholder while waiting.
- History sidebar: open/close, Esc, search filter.

### `app/static/css/style.css`: design

- Colours are **CSS variables** (`--bg`, `--text`, `--accent`, …) in `:root`.
- Dark mode redefines the same variables inside `@media (prefers-color-scheme: dark)`.
- Responsive: the sidebar covers the page on small screens and pushes it on wide screens.

---

## 8. Key concepts to learn

| Concept | Where to see it | Learn more |
|---|---|---|
| Virtual environment | `.venv/` | Each project gets its own isolated packages. Always activate it first. |
| `pip` + `requirements.txt` | project root | `pip install -r requirements.txt` installs exact versions. |
| Environment variables / `.env` | `config.py` | Keep secrets out of code. |
| Flask routing | `routes.py` | `@bp.get("/")` connects a URL to a function. |
| Jinja2 templates | `index.html` | HTML with variables, loops and auto-escaping. |
| HTTP GET vs POST | `routes.py` | GET shows a page, POST changes something. |
| Post/Redirect/Get | `ask()` | Avoids "resend form?" on refresh. |
| `multipart/form-data` | `<form enctype=...>` | Needed to upload files. |
| SQLite + parameterised SQL | `history.py` | `execute("... WHERE id = ?", (id,))` prevents SQL injection. |
| Context managers (`with`) | `history.py` | Automatically close or commit database connections. |
| Type hints | everywhere | `def ask(self, prompt: str) -> GeminiReply`: documentation that tools understand. |
| `@dataclass` | `GeminiReply` | A quick class for holding data. |
| Exceptions | `routes.py`, `attachments.py` | `raise AttachmentError(...)` / `try ... except`. |
| Base64 | `attachments.py` | Binary files sent as text inside JSON. |
| LLM API basics | `gemini.py` | Model, input, output text, conversation ids, rate limits. |

---

## 9. Coming from PHP? A comparison

| PHP / Laravel | This Python app |
|---|---|
| `composer.json` + `vendor/` | `requirements.txt` + `.venv/` |
| `composer install` | `pip install -r requirements.txt` |
| Apache/WAMP runs `index.php` | `python main.py` runs its own server (port 5050) |
| `.env` + `env('KEY')` | `.env` + `os.getenv("KEY")` (via python-dotenv) |
| `routes/web.php` | `app/routes.py` |
| Controller method | Route function (`index()`, `ask()`) |
| Blade `{{ $var }}`, `@if`, `@foreach` | Jinja2 `{{ var }}`, `{% if %}`, `{% for %}` |
| Service class in `app/Services` | `app/services/*.py` |
| Eloquent / PDO | `sqlite3` with `?` placeholders |
| `public/` folder | `app/static/` |
| `return redirect()->route(...)` | `return redirect(url_for(...))` |
| `$request->input('prompt')` | `request.form.get("prompt")` |
| `$request->file('files')` | `request.files.getlist("files")` |
| `php artisan serve` | `python main.py` |

---

## 10. Troubleshooting

| Problem | Cause and fix |
|---|---|
| `ModuleNotFoundError: No module named 'google'` | Packages not installed in this venv. Activate `.venv`, then `pip install -r requirements.txt`. The package is **`google-genai`** (not the old `google-generativeai`). |
| "API key error: the AI_API_KEY in .env is not valid" | Wrong key. Get one at <https://aistudio.google.com/apikey>, save `.env`. |
| Changed the key but nothing changed | Restart `python main.py` once. After that, debug mode reloads `.env` automatically. |
| `localhost/llm-api-demo/main.py` shows code or does nothing | Apache doesn't run Python. Use `python main.py` and <http://127.0.0.1:5050>. |
| A different app answers on the port (e.g. "Route not found") | Another program uses that port. Change `PORT` in `.env`. |
| "The model is busy right now (high demand)" | Google-side 503. Wait, or set another `GEMINI_MODEL` (the `-lite` models are usually less busy). |
| "Rate limit reached" | Too many requests, or the model isn't included in your plan. Wait, or use another model. |
| "Model not available" | The model name is wrong or retired. List the models your key can use (Exercise 1). |
| Answers show `**stars**` instead of bold | The Markdown libraries load from cdnjs; you're probably offline. Plain text is the fallback. |
| VS Code: `Import "app" could not be resolved` | Select the `.venv` interpreter: `Ctrl+Shift+P` → *Python: Select Interpreter*. |

---

## 11. Exercises to practise

Start with the easy ones. Each builds on the architecture above.

1. **List available models** *(easy)*. In a Python shell (with `.venv` active):
   ```python
   from app.config import Config
   from google import genai
   client = genai.Client(api_key=Config.GEMINI_API_KEY)
   for m in client.models.list():
       print(m.name)
   ```
2. **Change the suggestions** *(easy)*. Edit `SUGGESTIONS` in `routes.py`.
3. **Add a system instruction** *(easy)*. Pass
   `system_instruction="You are a helpful assistant. Answer briefly."` to
   `interactions.create()` in `gemini.py`. Make it configurable in `.env`.
4. **Show the model name per answer** *(easy)*. `t.model` is already saved; display it in `index.html`.
5. **Add a "Regenerate" button** *(medium)*. A new route that asks the last question again.
6. **Write tests** *(medium)*. Use `pytest` and Flask's `app.test_client()`. Replace
   Gemini with a fake so tests don't call the real API:
   ```python
   from app import create_app
   from app.config import Config
   from app.services.gemini import GeminiReply

   def test_ask_saves_answer(tmp_path):
       class TestConfig(Config):
           HISTORY_DB = str(tmp_path / "test.db")
       app = create_app(TestConfig)
       app.extensions["gemini"].ask = lambda *a, **k: GeminiReply("Hi!", "id-1")
       client = app.test_client()
       response = client.post("/", data={"prompt": "Hello"})
       assert response.status_code == 302
   ```
7. **Rename a chat** *(medium)*. Add a `title` column and a rename form in the sidebar.
8. **Stream the answer word by word** *(hard)*. Use the SDK's streaming mode, a
   streaming Flask response, and `fetch()` in `app.js`.
9. **Switch provider** *(hard)*. Write an `OpenAIService` or `ClaudeService` with the same
   `ask()` method, and choose it with a setting in `.env`. Only `services/` and
   `create_app()` should need changes. This shows why the service layer exists.
10. **Deploy** *(hard)*. Run with a production server such as `waitress`
    (`pip install waitress`, then `waitress-serve --port=5050 main:app`) and set
    `FLASK_DEBUG=0`.

---

### Tech stack

- **Python 3.14**: language
- **Flask 3.1**: web framework
- **google-genai 3.6**: official Google Gemini SDK (Interactions API)
- **python-dotenv**: loads `.env`
- **SQLite**: built into Python, no server needed
- **marked + DOMPurify** (from cdnjs): safe Markdown rendering in the browser
