# Operations

How to look after the files API once it runs, in Kiri on the Mac or on the store's server. To
install it, see [Running it in Kiri](../README.md#running-it-in-kiri) and
[Running it on the server](../README.md#running-it-on-the-server).

## Is it working?

```sh
docker ps --filter name=ilusia-files-api     # STATUS should end in (healthy)
curl -s http://127.0.0.1:4310/health          # {"status":"ok"}
```

Docker calls `/health` every 30 seconds and marks the container `unhealthy` after three failures
in a row. The first 20 seconds after it starts do not count.

## Logs

```sh
docker logs --tail 100 ilusia-files-api
```

When it starts well, the last line is `Ready; photos go to the 'files' collection.` Then, when it
deletes unused photos, `Deleted 3 unused photos.`; it says nothing when there are none. Requests are
logged by uvicorn, one line each. The logs never contain the Infisical keys, `MONGODB_URI` or `INTERNAL_API_KEY`.

## Updating

In Kiri:

```sh
git pull && ./scripts/up.sh
```

On the server:

```sh
cd ~/ilusia/files-api && git pull && ./scripts/up-server.sh
```

Both rebuild the image and replace the container. Photos are in MongoDB, not in the container, so
nothing is lost; while it restarts, for a few seconds, the Ilusia service cannot save or show
photos.

## Going back to an earlier version

```sh
git log --oneline              # pick the commit that worked
git checkout <commit>
./scripts/up-server.sh         # or ./scripts/up.sh in Kiri
```

Return to `main` with `git checkout main` once the problem is fixed.

A commit from before the four APIs shared the Compose project `apis` still starts the
API in its own project, and cannot replace a container of `apis` with the same name. Remove it
first with `kiri rm -f ilusia-files-api` (or `~/.kiri/bin/kiri rm -f ilusia-files-api` in Kiri).

To stop using the API altogether, remove `FILES_API_URL` from the Ilusia service and restart it:
it then keeps the photos itself, in the same collection, and sees all the photos the API saved.

## Problems

### The container stops a minute after starting

It could not read `MONGODB_URI` or `INTERNAL_API_KEY` from Infisical. It waits a minute before stopping so the restarts
do not lock the machine identity with too many sign-ins. The log says why:

| Log                                                  | What to do                                                                 |
| ---------------------------------------------------- | -------------------------------------------------------------------------- |
| `Missing settings: INFISICAL_PROJECT_ID.`            | Fill it in `.env` (see `.env.example`).                                    |
| `Missing settings: INFISICAL_CLIENT_ID, ...`         | The keys did not reach the container: start it with the script, not with `compose up`. |
| `Infisical answered 401 to the sign-in.`             | The keys are wrong or expired. Fix them in the Keychain (Kiri) or in `~/ilusia/infisical.env` (server). |
| `Infisical answered 403 when reading MONGODB_URI.`   | The identity cannot read that project or environment: check `INFISICAL_ENV`. |
| `Infisical answered 404 when reading MONGODB_URI.`   | There is no `MONGODB_URI` in that environment of the project.             |
| `Infisical answered 404 when reading INTERNAL_API_KEY.` | There is no `INTERNAL_API_KEY` there: create it (`openssl rand -hex 32`). |
| `INTERNAL_API_KEY is empty.`                         | Give `INTERNAL_API_KEY` a value in Infisical.                              |
| `Infisical could not be reached (ConnectError).`     | Infisical is down, or the container has no route to it. On the server, check that `compose.server.yaml` was used. |

After several wrong sign-ins Infisical locks the identity for a while. Fix the cause first, then
start it once and wait.

### `unhealthy`, or `/health` answers 503

The API runs but MongoDB does not answer. The log says `Database error:` and the kind of error.
Check that MongoDB is running and that `MONGODB_URI` in Infisical points to it. The API reconnects
by itself once the database is back; there is no need to restart it.

### `Invalid host header`

The request was addressed to a name that is not in `ALLOWED_HOSTS`, such as the computer's name or
`host.docker.internal`. The Ilusia service must use `FILES_API_URL=http://127.0.0.1:4310`.

### Ilusia saves photos but not through the API

The Ilusia service only forwards to the API when `FILES_API_URL` is set: in `local.env` in Kiri,
in its `compose.yaml` on the server. After setting it, restart the Ilusia service. If the API logs
no `POST /api/files` when a photo is saved, the Ilusia service is not forwarding.

### The log says `Refused a request without the internal key`

Something called the API without the key. If it is the Ilusia service, photos do not save or show:
it is older than 1.9.0, or its log says `Falta INTERNAL_API_KEY…`. Update it, or add the secret to
Infisical, and restart it. Anything else calling the API is refused, as it should be.

### A photo does not show

```sh
curl -s -o /dev/null -w '%{http_code}\n' -H "X-Internal-Key: $INTERNAL_API_KEY" \
  http://127.0.0.1:4310/api/files/<id>
```

`404` means there is no document with that `_id` in the collection; it may have been removed by
the cleanup of unused photos. `200` means the API has it, and the problem is between the browser
and the Ilusia service.
