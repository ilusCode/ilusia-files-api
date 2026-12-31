# Changelog

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions
follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.2.2] - 2026-12-31

### Changed

- **The four APIs form one group in Kiri.** They share the Compose project `apis`; this one is its
  `files` service, with its own network on the Mac. The container keeps the name `ilusia-files-api`.
  The start scripts build the image, remove the container of the old project once, and start it
  ignoring the other APIs as orphans. Never use `--remove-orphans`: it would remove the others.

### Fixed

- **The logs command in `docs/operations.md` works again.** It still named the container
  `ilusia-files-api-api-1`; it is `ilusia-files-api` since version 1.0.2.

## [1.2.1] - 2026-12-24

### Changed

- **Dependencies:** FastAPI 0.168.4 and Uvicorn 0.58.0; for development, httpx2 2.18.2 and Ruff
  0.17.8. `requirements.lock` is written again with `scripts/lock.sh`.

## [1.2.0] - 2026-12-21

### Security

- **Only the Ilusia service is answered.** Every request but `/health` must carry the
  `INTERNAL_API_KEY` secret of Infisical in `X-Internal-Key`, which Ilusia sends from its version
  1.9.0; any other gets `403 {"error": "Only the Ilusia service may call this API."}`, so another
  program on the server cannot read the photos or upload one by calling the API directly. The key
  is compared in constant time and never logged. The API reads it from Infisical with the database
  address, in the same sign-in, or from `INTERNAL_API_KEY`, and does not start without it. Update
  Ilusia to 1.9.0 first.

### Changed

- **CONTRIBUTING explains Dependabot's pip pull requests.** They update `requirements.txt` but not
  `requirements.lock`, so they fail CI until `scripts/lock.sh` writes the lock on their branch.

## [1.1.1] - 2026-12-21

### Security

- **Every package is locked and audited.** `requirements.lock` lists every package the API needs,
  the packages they need included, at an exact version and with the hashes of their files; the
  container installs only those, and refuses a file whose hash does not match. CI looks for known
  vulnerabilities in them on every change and every Monday (`pip-audit`). After changing
  `requirements.txt`, `scripts/lock.sh` writes the lock again.

### Added

- **Requests and responses in the README.** An example of what each route receives and answers,
  errors included, so the API can be understood and checked by hand without reading the code.

## [1.1.0] - 2026-12-15

### Added

- **Deletes the photos no product uses.** On start and every `CLEANUP_HOURS` (24) after, it
  deletes the photos that no product lists in the app's `images` collection and that were saved
  more than a day ago, the same rule and query as the Ilusia service, which leaves it to this API
  from its version 1.7.0 when `FILES_API_URL` is set. While a save of the app is left halfway
  (`pending` in the `state` collection) it deletes nothing and tries again 10 minutes later, as
  it does when MongoDB cannot be used. New settings: `CLEANUP_HOURS`, `IMAGES_COLLECTION` and
  `STATE_COLLECTION`.

## [1.0.2] - 2026-12-14

### Added

- **Categories in the release notes.** `.github/release.yml` sorts the pull requests by label
  (breaking changes, security, added, fixed, documentation, dependencies, maintenance), and the
  contributing guide says which label each pull request gets.

### Changed

- **The container is called `ilusia-files-api`.** It was `ilusia-files-api-api-1`, the name
  Compose makes from the project and the service.

## [1.0.1] - 2026-12-14

### Changed

- The container runs on Python 3.15 (it was 3.14).
- CI runs the tests on Python 3.15, the same as the container, with `actions/checkout` and
  `actions/setup-python` v7.

## [1.0.0] - 2026-12-14

The first published version.

### Added

- `POST /api/files` saves a photo and answers its id; `GET /api/files/{id}` serves it, with a
  cache of one year. Same MongoDB collection and document shape as the Ilusia service.
- Checks the bytes of each image against its type (JPEG, PNG, GIF, WebP, AVIF), and a size
  limit of 10 MB.
- Reads `MONGODB_URI` from Infisical, with its keys as Docker secrets.
- `GET /health`, trusted host names, security headers and the API docs off by default.
- Containers for Kiri on the Mac (`scripts/up.sh`) and for the server, next to Ilusia
  (`scripts/up-server.sh`).
- **Documentation.** `docs/api.md`, a reference of the routes with examples, every error message
  and the shape of the stored documents. `docs/operations.md`, how to check, update and roll back
  the API and solve the usual problems.
- **Repository.** GPL-3.0 license, the same as Ilusia. A CI workflow runs ruff, the tests and the
  image build on every push and pull request. Contributing guide, security policy, code of
  conduct, issue and pull request templates, and monthly dependency updates (Dependabot).

[Unreleased]: https://github.com/ilusCode/ilusia-files-api/compare/v1.2.2...HEAD
[1.2.2]: https://github.com/ilusCode/ilusia-files-api/compare/v1.2.1...v1.2.2
[1.2.1]: https://github.com/ilusCode/ilusia-files-api/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/ilusCode/ilusia-files-api/compare/v1.1.1...v1.2.0
[1.1.1]: https://github.com/ilusCode/ilusia-files-api/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/ilusCode/ilusia-files-api/compare/v1.0.2...v1.1.0
[1.0.2]: https://github.com/ilusCode/ilusia-files-api/compare/v1.0.1...v1.0.2
[1.0.1]: https://github.com/ilusCode/ilusia-files-api/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/ilusCode/ilusia-files-api/releases/tag/v1.0.0
