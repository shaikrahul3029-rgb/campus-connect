# Campus Connect (CC)

A multi-college portal: students see their timetable, exams, results, syllabus, assignments, rooms and
announcements; faculty and administrators manage them. One server serves both the API and the web app.

## Read this first: differences from the original specification

| Asked for | Used instead | Why / what it means |
|---|---|---|
| FastAPI | Starlette + Pydantic (what FastAPI is built on) | Not installable where this was built. Same REST paths and validation. |
| SQLAlchemy ORM | Plain SQL schema + small libpq layer (`app/db.py`) | Same. All values are bound parameters. No ORM models and no migration tool. |
| Vite | esbuild + Tailwind compiler (`frontend/build.mjs`) | Same. `npm run dev` rebuilds on save; refresh the browser. |
| React Router, Lucide | Small local router and icon set | Same. |
| Cloudinary / cloud storage | Local disk, served through permission checks | Back up `UPLOAD_DIR`. Swap in `app/routes/files.py` for cloud storage. |
| AI chatbot | Rule-based retrieval assistant (`app/chatbot.py`) | No language model. Answers only from records, with sources; understands common questions, in English. |
| Code execution | Judge0 integration | Needs your own `JUDGE0_URL`. Not tested against a real Judge0 server. Multiple-choice works without it. |

Other limits: no coding question bank is included beyond demo samples (faculty add their own); coding exercises
check one input/output case; each account belongs to one institution; "view only" documents hide the download
button but anything viewable can still be saved; anyone can register a new institution (add approval before
opening to the public).

## Run it

### Option A: Docker (simplest)

    docker compose up --build -d
    docker compose exec app python seed.py      # demo data
    # open http://localhost:8000

The Docker files have not been run; the steps in option B are what was tested (on Linux).

### Option B: Manual

Needs Python 3.11+, Node 20+, PostgreSQL 15+.

    # 1. database
    createdb campus_connect                      # or: CREATE DATABASE campus_connect;
    # 2. backend
    cd backend
    python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env                         # Windows: copy .env.example .env  (then set DATABASE_URL)
    python seed.py                               # creates tables and demo data
    # 3. frontend: a built copy is already in frontend/dist, so skip this unless you change the UI
    cd frontend && npm install && npm run build
    # 4. start (in backend/)
    uvicorn app.main:app --reload --port 8000    # open http://localhost:8000

Tables are created automatically at startup from `backend/app/schema.sql`. That only adds missing tables;
changing an existing column needs your own `ALTER TABLE`.

## Demo accounts (password `Demo@1234`)

| Role | Email | Notes |
|---|---|---|
| College admin | admin@demo.edu | everything |
| Faculty | faculty@demo.edu | no departments, map or results permission |
| Student | rahul@demo.edu, priya@demo.edu | CSE, semester 3 |
| Second college | admin@sunrise.edu, meena@sunrise.edu | to check isolation |

Invite codes: `STU-DEMO2026`, `FAC-DEMO2026`. Portal: `/college/narayana-engineering-college`.
Never load demo data on a public server (`seed.py` refuses when `APP_ENV=production`).

## Folder structure

    backend/
      app/main.py, http.py        app, auth, permissions, errors
      app/schema.sql              database model (every institution table has institution_id)
      app/resources.py            field definitions that drive all faculty CRUD and forms
      app/routes/                 auth, institutions, manage, student, files, extras
      app/chatbot.py, notify.py, security.py, db.py, config.py, openapi.py
      seed.py, tests/
    frontend/
      src/App.tsx                 layout, menus, routing
      src/pages/                  Auth, Dashboard, Campus, Academic, Social, Settings, Manage
      src/components/             ui, icons, ResourceManager
      src/lib/                    api, router
    docs/API.md

## API documentation

`docs/API.md`, or while running: `/api/openapi.json` and `/api/docs` (Swagger UI, loaded from a CDN).

## Security

scrypt password hashes; revocable JWT sessions; hashed six-digit codes that expire, allow 5 tries and work once;
rate limits; role and per-faculty permissions; composite foreign keys so rows cannot link across colleges;
uploads checked by type and content; activity log. Sign-in tokens are kept in browser storage, so keep
third-party scripts out of the app. This has not had an independent security audit.

## Tests

    createdb campus_connect_test
    pip install -r requirements-dev.txt
    TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/campus_connect_test python -m pytest -q

The tests erase that database. Type check the frontend with `npm run typecheck`.

## Deployment

1. Use a managed PostgreSQL (with backups) and a host that runs the Dockerfile and has a persistent disk
   mounted at `/data/uploads`.
2. Set `APP_ENV=production`, `DATABASE_URL`, a random `JWT_SECRET` (`python -c "import secrets;print(secrets.token_urlsafe(48))"`)
   and the `SMTP_*` values. Without SMTP, password reset emails are not sent.
3. Put HTTPS in front. Limit request bodies at the proxy (nginx: `client_max_body_size 11m;`).
4. Set uvicorn's `--forwarded-allow-ips` to your proxy's address, otherwise rate limits see every user as one.
5. Run a single app process (rate limits are in memory).
6. Register your institution at `/register-college`, then share the invite codes from the admin overview.
