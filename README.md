# Ilusia files API

Stores and serves the product photos of the Ilusia sales manager, with FastAPI and MongoDB.

The Ilusia service (Node) forwards `/api/files` here when its `FILES_API_URL` is set; the app in the
browser keeps calling the same routes. Photos live in the same MongoDB collection (`files`) and with
the same document shape as before, `{ _id, type, data, createdAt }`, so the photos saved earlier and
the backups keep working unchanged. It also deletes the photos no product has used for more than a
day, when it starts and every day after, as the Ilusia service did on start.

```mermaid
flowchart LR
  B["Browser"] --> N["Ilusia service (Node)<br/>127.0.0.1:4300"]
  N -- "/api/files" --> F["Files API (this)<br/>127.0.0.1:4310, in Kiri"]
  N -- "everything else" --> M[("MongoDB")]
  F --> M
  F -. "MONGODB_URI, INTERNAL_API_KEY" .-> I["Infisical"]
```

## Routes

| Route                 | Purpose                                                                    |
| --------------------- | -------------------------------------------------------------------------- |
| `POST /api/files`     | Saves the raw body as a photo; `Content-Type` is its type. `201 { id }`.   |
| `GET /api/files/{id}` | Returns a photo, cacheable for a year since it never changes.              |
| `GET /health`         | `{ status: "ok" }` if MongoDB answers; the container's health check uses it. |

Errors are `{ "error": "..." }`, like those of the Node service: `400` not an accepted image, `403`
without the internal key, `413` larger than 10 MiB, `404` no such photo, `503` the database could
not be used.

[docs/api.md](docs/api.md) has examples of each route, every error message and the shape of the
stored documents.

## Requests and responses

The API answers only on this computer, so these are for checking it by hand there; in normal use
the browser calls the Ilusia service, which forwards `/api/files` here. Every request but
`/health` carries the `INTERNAL_API_KEY` secret of Infisical in `X-Internal-Key`; `<INTERNAL_API_KEY>`
stands for it.

**Save a photo.** The body is the image itself, with its type in `Content-Type`:

```http
POST /api/files HTTP/1.1
Host: 127.0.0.1:4310
X-Internal-Key: <INTERNAL_API_KEY>
Content-Type: image/jpeg
Content-Length: 48213

<the bytes of the JPEG>
```

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"id": "6f1c6f5e-1f6e-4b8e-9a51-6d3f1f0f0a11"}
```

**Get a photo:**

```http
GET /api/files/6f1c6f5e-1f6e-4b8e-9a51-6d3f1f0f0a11 HTTP/1.1
Host: 127.0.0.1:4310
X-Internal-Key: <INTERNAL_API_KEY>
```

```http
HTTP/1.1 200 OK
Content-Type: image/jpeg
Cache-Control: private, max-age=31536000, immutable

<the bytes of the JPEG>
```

**Health:**

```http
GET /health HTTP/1.1
Host: 127.0.0.1:4310
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"status": "ok"}
```

**An error,** such as a type that is not an accepted image:

```http
POST /api/files HTTP/1.1
Host: 127.0.0.1:4310
X-Internal-Key: <INTERNAL_API_KEY>
Content-Type: image/svg+xml

<svg ...>
```

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error": "The content type is not valid."}
```

**Without the key,** or with another one:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"error": "Only the Ilusia service may call this API."}
```

[docs/api.md](docs/api.md) has the same with `curl`, and every error message.

## Rules

- Only JPEG, PNG, WebP, GIF and AVIF, and the first bytes must be those of the declared type.
- Ids are random UUIDs; anything else is a `404` without asking the database.
- Photos that no product lists in `images` and that are more than a day old are deleted on start
  and every `CLEANUP_HOURS`; never while a save of the app is left halfway. See
  [docs/api.md](docs/api.md#deleting-the-unused-photos).
- Only requests addressed to `localhost` or `127.0.0.1` are served (`ALLOWED_HOSTS`), and the
  container publishes its port on `127.0.0.1` only: other computers cannot reach it.
- Only the Ilusia service is answered: every request but `/health` must carry the
  `INTERNAL_API_KEY` secret in `X-Internal-Key`, compared in constant time; any other gets `403`
  and a log line that never shows what was sent. It does not start without the key, and needs
  Ilusia 1.9.0 or later, which sends it: update Ilusia first.
- Every answer carries `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` and
  `Referrer-Policy: no-referrer`. The interactive docs are off unless `ENABLE_DOCS=true`.

## Settings

| Variable                  | Default                      | Meaning                                         |
| ------------------------- | ---------------------------- | ----------------------------------------------- |
| `MONGODB_URI`             |                              | The database; if missing, read from Infisical.  |
| `INTERNAL_API_KEY`        |                              | The key Ilusia sends; if missing, read from Infisical. |
| `INFISICAL_DOMAIN`        |                              | The store's own Infisical server.               |
| `INFISICAL_PROJECT_ID`    |                              | The Ilusia project in Infisical.                |
| `INFISICAL_ENV`           | `dev`                        | Its environment.                                |
| `INFISICAL_CLIENT_ID`     |                              | Machine identity; a Docker secret in Kiri.      |
| `INFISICAL_CLIENT_SECRET` |                              | Machine identity; a Docker secret in Kiri.      |
| `FILES_COLLECTION`        | `files`                      | The MongoDB collection.                         |
| `IMAGES_COLLECTION`       | `images`                     | The products' photos, read by the cleanup.      |
| `STATE_COLLECTION`        | `state`                      | The data's revision, read by the cleanup.       |
| `CLEANUP_HOURS`           | `24`                         | Hours between cleanups; `0` turns them off.     |
| `MAX_FILE_SIZE`           | `10485760`                   | Bytes.                                          |
| `ALLOWED_HOSTS`           | `["localhost","127.0.0.1"]`  | Names it answers to.                            |
| `STARTUP_RETRY_SECONDS`   | `60`                         | Wait before stopping when it cannot start.      |
| `ENABLE_DOCS`             | `false`                      | Serves `/docs` and `/openapi.json`.             |

If it cannot read Infisical it waits a minute before stopping, so the container's restarts do not
lock the identity with too many sign-ins.

## Running it in Kiri

```sh
cp .env.example .env      # and fill in INFISICAL_PROJECT_ID (it is not a secret)
./scripts/up.sh           # builds the image and starts the container
docker ps                 # ilusia-files-api ... (healthy) 127.0.0.1:4310->4310/tcp
```

`scripts/up.sh` reads the Infisical keys from the macOS Keychain (service `ilusia-infisical`, the
same entries the Ilusia app uses) and hands them to the container as Docker secrets: they are not
written to any file. The container runs as a user without privileges, without Linux capabilities
and with `no-new-privileges`; it restarts on its own unless stopped.

Then, in the Ilusia app, `local.env` holds `FILES_API_URL=http://127.0.0.1:4310` and `npm start`
forwards the photos here. Without that line, the Node service keeps the photos itself, in the same
collection.

To stop it: `~/.kiri/bin/kiri compose down`.

## Running it on the server

The same image runs on the store's server, next to the Ilusia container, from `~/ilusia/files-api`:

```sh
git clone https://github.com/ilusCode/ilusia-files-api.git ~/ilusia/files-api
cd ~/ilusia/files-api
sed -n 's/^ *project-id: */INFISICAL_PROJECT_ID=/p' ../app/.infisical.yaml > .env
echo INFISICAL_ENV=dev >> .env
./scripts/up-server.sh
```

`scripts/up-server.sh` takes the keys from `~/ilusia/infisical.env`, the server's machine identity
that the Ilusia container already uses, and adds `compose.server.yaml`: the server's network, to
reach Infisical and MongoDB there, listening only on `127.0.0.1:4310`.

To update it: `git pull && ./scripts/up-server.sh`.

The Ilusia service on the server uses it once it runs a version that knows `FILES_API_URL`, with
`FILES_API_URL: http://127.0.0.1:4310` in its `compose.yaml`.

[docs/operations.md](docs/operations.md) explains how to check it, read its logs, update it, go
back to an earlier version and solve the usual problems.

The four APIs share the Compose project `apis`, so Kiri shows them as one group; this one is the
`files` service. The start scripts ignore the other three as orphans. Never run
`compose up` or `compose down` with `--remove-orphans`: it would remove the other APIs.

## Development

```sh
python3.15 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
.venv/bin/ruff check . && .venv/bin/ruff format --check .
MONGODB_URI=... INTERNAL_API_KEY=... .venv/bin/uvicorn app.main:app --port 4310 --reload
```

`requirements.txt` names the packages the API uses; `requirements.lock`, which the container
installs, pins them and every package they need, with their hashes. After changing
`requirements.txt`, run `scripts/lock.sh` and commit both. CI audits the lock with `pip-audit` on
every change and every Monday.

The tests use a repository in memory and a fake Infisical, so they need neither.

## Layout

```
app/
  main.py                 app factory, startup, middleware and error answers
  api/files.py            /api/files routes
  api/health.py           /health
  core/config.py          settings (environment and Docker secrets)
  core/infisical.py       reads MONGODB_URI and INTERNAL_API_KEY from Infisical
  services/files.py       rules: types, size, ids
  repositories/files.py   MongoDB access
docs/
  api.md                  routes, errors and stored documents, with examples
  operations.md           checking, updating, going back and problems
tests/
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [CHANGELOG](CHANGELOG.md). Report security problems
privately, as [SECURITY.md](SECURITY.md) explains. Everyone follows the
[Code of Conduct](CODE_OF_CONDUCT.md).

## License

[GPL-3.0](LICENSE), the same as Ilusia.
