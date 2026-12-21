# API reference

The files API answers only on `127.0.0.1:4310`, and only to requests addressed to `localhost` or
`127.0.0.1`. In normal use nobody calls it directly: the browser calls the Ilusia service, which
forwards `/api/files` here. The examples below are for checking it by hand on the same computer.

Every request but `/health` must carry the key the Ilusia service sends, the `INTERNAL_API_KEY`
secret of Infisical, in `X-Internal-Key`. The examples take it from the shell variable
`INTERNAL_API_KEY`; set it with `read -rs INTERNAL_API_KEY`, so it stays out of the history. A
request without it, or with another, is
`403 {"error": "Only the Ilusia service may call this API."}`.

Every answer carries these headers:

```
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: no-referrer
```

## Save a photo

`POST /api/files`

The body is the image itself, not a form or JSON. `Content-Type` says its type; parameters such as
`; charset=binary` are ignored.

```sh
curl -s -X POST http://127.0.0.1:4310/api/files \
  -H "X-Internal-Key: $INTERNAL_API_KEY" \
  -H 'Content-Type: image/jpeg' \
  --data-binary @photo.jpg
```

```
HTTP/1.1 201 Created
Content-Type: application/json

{"id": "6f1c6f5e-1f6e-4b8e-9a51-6d3f1f0f0a11"}
```

The id is a new random UUID. The photo is saved only if all of these hold:

| Check                                                           | Otherwise                                         |
| --------------------------------------------------------------- | ------------------------------------------------- |
| The type is `image/jpeg`, `image/png`, `image/webp`, `image/gif` or `image/avif`. | `400 {"error": "The content type is not valid."}` |
| The body is at most `MAX_FILE_SIZE` bytes (10 MiB).             | `413 {"error": "The content is too large."}`      |
| The first bytes are those of the declared type.                 | `400 {"error": "The content is not that type of image."}` |

The size is checked against `Content-Length` before reading, and again while reading, so a large
body is refused without being kept in memory. SVG is not accepted: it can carry scripts.

## Get a photo

`GET /api/files/{id}`

```sh
curl -s -o photo.jpg -D - -H "X-Internal-Key: $INTERNAL_API_KEY" \
  http://127.0.0.1:4310/api/files/6f1c6f5e-1f6e-4b8e-9a51-6d3f1f0f0a11
```

```
HTTP/1.1 200 OK
Content-Type: image/jpeg
Cache-Control: private, max-age=31536000, immutable
```

A photo never changes once saved, so the browser keeps it for a year and does not ask again.

If there is no photo with that id, or the id is not a UUID written in lowercase with dashes, the
answer is `404 {"error": "Not found."}`. Ids that are not UUIDs never reach the database.

## Health

`GET /health`

```sh
curl -s http://127.0.0.1:4310/health
```

```json
{"status": "ok"}
```

It asks MongoDB for a `ping`. If the database does not answer, it is
`503 {"error": "The database could not be used."}`, and after three failed checks Docker marks the
container `unhealthy`.

## Errors

All errors are JSON with one field, `error`, as in the Node service:

| Status | When                                                                   |
| ------ | ---------------------------------------------------------------------- |
| `400`  | Not an accepted image, or a request the API cannot read.                |
| `400`  | The `Host` is not in `ALLOWED_HOSTS`. This one is plain text, `Invalid host header`. |
| `403`  | Without `X-Internal-Key`, or with a key that is not `INTERNAL_API_KEY`. |
| `404`  | No such photo, or no such route.                                        |
| `405`  | A route called with another method, such as `DELETE /api/files/{id}`.   |
| `413`  | Larger than `MAX_FILE_SIZE`.                                            |
| `503`  | MongoDB could not be used. The log says which error, never the address. |

There is no route to delete or replace a photo.

## Deleting the unused photos

A photo is uploaded before its product is saved, and stays when the product loses it. So the API
deletes, when it starts and every `CLEANUP_HOURS` (24) after, the photos that no product lists in
the app's `images` collection and that were saved more than a day ago: the same rule, and the same
query, as the Ilusia service, which stops doing it when it uses this API (Ilusia 1.7.0).

```js
db.files.deleteMany({ _id: { $nin: db.images.distinct("files") }, createdAt: { $lt: oneDayAgo } })
```

While a save of the app is left halfway (`state.pending` in the `state` collection), whose photos
may not be in `images` yet, it deletes nothing and tries again 10 minutes later; so it does if
MongoDB cannot be used. It only reads `images` and `state`, never changes them. `CLEANUP_HOURS=0`
turns it off.

## How a photo is stored

One document per photo in the `files` collection, the same shape the Node service uses:

```js
{
  _id: "6f1c6f5e-1f6e-4b8e-9a51-6d3f1f0f0a11", // the id, as a string
  type: "image/jpeg",                           // the Content-Type it was saved with
  data: BinData(0, "..."),                     // the bytes
  createdAt: ISODate("2026-12-14T10:00:00Z")   // UTC
}
```

Photos saved by either service can be read by the other, and the backups need no change.

## Interactive docs

`/docs` and `/openapi.json` answer `404` unless the API starts with `ENABLE_DOCS=true`. To look at
them while developing:

```sh
ENABLE_DOCS=true MONGODB_URI=... INTERNAL_API_KEY=... .venv/bin/uvicorn app.main:app --port 4310 --reload
open http://127.0.0.1:4310/docs
```

Do not turn them on in the containers.
