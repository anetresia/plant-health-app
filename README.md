# PlantCare AI

PlantCare AI is a personal plant journal with photo-assisted health assessments. Users can manage their collection, save and resume health checks, and publish selected completed assessments to a read-only community gallery. Gemini receives photos submitted for analysis. PlantCare saves the assessment; a community photo is stored only after separate approval.

The frontend is React and Vite. The API is FastAPI, with SQLAlchemy and MySQL. Passwords use salted scrypt hashes and authenticated routes use short-lived JWTs.

## Local setup

Use Python 3.14, Node.js 24 LTS, and a MySQL 8.0-compatible server. These are the runtime families used for local verification.

1. Provision a local MySQL database and an account for PlantCare. Copy [backend/.env.example](backend/.env.example) to `backend/.env` and replace the placeholders. Generate a random JWT signing secret of at least 32 bytes. Keep the real file outside Git.
2. From `backend`, create and activate a virtual environment, then install `python -m pip install -r requirements.txt`. Initialize a fresh database with `python -m app.migrate`. For an existing database, follow the migration guidance below.
3. From `backend`, start `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload`.
4. From `frontend`, run `npm ci` and `npm run dev -- --host 127.0.0.1 --port 5173 --strictPort`. The frontend defaults to the local API. Copy [frontend/.env.example](frontend/.env.example) to `frontend/.env.local` if you want to set the URL explicitly.

The frontend is at `http://127.0.0.1:5173`. API liveness is `GET /`, database and schema readiness is `GET /ready`, and API documentation is at `/docs`.

## Configuration

| Setting | Purpose |
|---|---|
| `APP_ENV` | Set `production` for hosted API deployments. Development is the local default. |
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | MySQL connection settings. Production requires explicit values. |
| `JWT_SECRET` | Backend-only signing secret of at least 32 bytes. Use a separate secret per environment. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Backend-only Gemini key and optional model override. |
| `CORS_ORIGINS` | Comma-separated browser origins. Use explicit HTTPS origins in production. |
| `ALLOW_SIGNUPS` | Set to `true` to allow registration. Production defaults to closed registration. |
| `VITE_API_URL` | Browser-visible API origin. Production builds require an HTTPS origin. Never put a credential in a `VITE_` variable. |

## Existing databases and migration

1. Stop application writes and take a fresh backup. Restore it into a separate database and verify the contents before migrating the target.
2. Run `python -m app.migrate` only for a fresh database or a legacy schema that still needs the base ownership and analysis migration. For an existing compatible schema that lacks community sharing, run `python -m app.migrate_community` from `backend`. Fresh schemas created from the current models already include community fields.
3. Verify the row counts and content after migration, then start the updated API and check `/ready`. MySQL DDL commits implicitly. If a migration stops partway, review its state and the verified restore before taking further action.

The community migration is additive and does not publish existing checks. Legacy plants remain unassigned because free-text owner names do not prove identity. After independently verifying a claim, an administrator can enroll a legacy profile with `python -m app.legacy_accounts enroll PERSON_ID` and assign an unowned plant with `python -m app.legacy_accounts assign PERSON_ID PLANT_ID`. The password is entered interactively. Deleting a plant through the application also deletes its checks in the same transaction.

## Deploy on your preferred host

- Run the ASGI API behind HTTPS. From `backend`, start `python -m uvicorn app.main:app --host 0.0.0.0 --port <listen-port>` with production environment variables. Keep MySQL on a private network. Use a migration identity with DDL rights and a lower-privilege runtime identity. Use `/ready` for checks that gate traffic.
- Build the frontend from `frontend` with `npm ci` and `npm run build` after setting the HTTPS `VITE_API_URL`. Serve `dist` with an SPA history fallback to `index.html` for app routes and ordinary handling for assets. The included [Vercel rewrites](frontend/vercel.json) are optional if using another provider.
- The API limits JSON account requests to 8 KiB and other request bodies to 6 MiB. Keep an edge request-body limit aligned with those values and account for multipart overhead. Configure trusted proxy IPs explicitly if using client-IP limits behind a reverse proxy.
- Account rate limits are per process and reset on restart. A single instance gets per-source and per-account limits. For multiple instances or public signup, enforce shared rate limits and automated signup protection at the edge before enabling registration. Configure a Gemini usage budget.
- JWTs expire after 30 minutes and are kept in browser session storage. Sign-out clears the browser token. An already-issued token remains valid until it expires. Publishing is opt-in, removes source photo metadata, and checks text for recognizable emails and credentials. Users still review the visible content before sharing.

## Verification

- Frontend, from `frontend`: `npm run lint`; set an HTTPS test or production API URL, then run `npm run build`. For a local-only build using the HTTP development API, run `npm run build -- --mode development`.
- Backend, from `backend`: `python -m pip check` and `python -m unittest discover -s tests -v`. Tests use isolated data and mock Gemini.
- Before serving real traffic, verify the setup from a clean install. Rehearse migration on a staging MySQL restore, then smoke-test readiness, direct Explore links, authentication, ownership, community sharing, and Gemini connectivity in that environment.
