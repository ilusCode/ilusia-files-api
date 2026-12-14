# Changelog

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions
follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- **Repository.** GPL-3.0 license, the same as Ilusia. A CI workflow runs ruff, the tests and the
  image build on every push and pull request. Contributing guide, security policy, code of
  conduct, issue and pull request templates, and monthly dependency updates (Dependabot).
- **Documentation.** `docs/api.md`, a reference of the routes with examples, every error message
  and the shape of the stored documents. `docs/operations.md`, how to check, update and roll back
  the API and solve the usual problems. `ENABLE_DOCS` is now in the README's settings.

### Changed

- `main` is the only branch: pull requests, CI, Dependabot and the server use it. There is no
  `develop` any more.

## 1.0.0 - 2026-12-14

### Added

- `POST /api/files` saves a photo and answers its id; `GET /api/files/{id}` serves it, with a
  cache of one year. Same MongoDB collection and document shape as the Ilusia service.
- Checks the bytes of each image against its type (JPEG, PNG, GIF, WebP, AVIF), and a size
  limit of 10 MB.
- Reads `MONGODB_URI` from Infisical, with its keys as Docker secrets.
- `GET /health`, trusted host names, security headers and the API docs off by default.
- Containers for Kiri on the Mac (`scripts/up.sh`) and for the server, next to Ilusia
  (`scripts/up-server.sh`).
