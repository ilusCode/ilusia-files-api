# Security policy

## Supported versions

Only the latest version gets fixes.

## Reporting a problem

Do not open a public issue. Report it privately with
[Report a vulnerability](https://github.com/ilusCode/ilusia-files-api/security/advisories/new),
with the steps to reproduce it and the version or commit.

You will get an answer within 7 days. Once it is fixed, it is published in the CHANGELOG and,
if you want, with credit to you.

## How the files API is meant to run

- It has no users or passwords: only the Ilusia service, on the same computer, should reach it.
  It listens on `127.0.0.1` only, never on the network or the open internet.
- It only answers to the host names in `ALLOWED_HOSTS`, and the API docs are off by default.
- It only accepts images whose bytes match their type, up to 10 MB each.
- `MONGODB_URI` is read from Infisical when the API starts. The Infisical keys reach the container
  as Docker secrets, never in the image or in the repository.
- The container runs as a user without privileges, with all capabilities dropped.

See [Rules](README.md#rules) and [Settings](README.md#settings) for the details.
