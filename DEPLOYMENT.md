# Deployment and rollback

This package targets one Linux Docker host with Compose v2 or newer and an **external PostgreSQL 16 database**. Only the HTTPS gateway publishes a port, on loopback by default. The API listens on a private Unix socket. A local staging run does not authorize real patient data or publish a hospital service.

## 1. Prepare the release

Use the release ZIP or run `python scripts/package_release.py` from a reviewed workspace. Never distribute the entire working tree or Git history. The supplied repository already tracked uploads and virtual-environment files. Ignore rules cannot untrack historical content.

Verify the ZIP digest against the separately supplied SHA-256 value. Extract it on a restricted host. Reserve adequate memory for the containers, the Docker build and the operating system. The API has a 2 GiB limit, including temporary files, and the gateway has 384 MiB. Validate these limits with representative images and your largest export before admitting traffic.

Create the following files on the deployment host, outside version control.

| File | Contents |
| --- | --- |
| `.env.production` | Copy `.env.example`. Set the runtime database URL, allowed export users and optional AI settings. |
| `secrets/fullchain.pem` | Trusted certificate chain for the actual portal hostname |
| `secrets/privkey.pem` | Matching private key readable by the gateway master only |
| `secrets/staff.htpasswd` | One password hash per staff member, readable by the nginx worker |

For Linux hosts with Apache's htpasswd utility, create named accounts interactively. Create the password file only once. Never use `-c` on an existing file.

```sh
umask 077
mkdir -p secrets
cp -n .env.example .env.production
test -e secrets/staff.htpasswd || htpasswd -cB -C 10 secrets/staff.htpasswd reception1
htpasswd -B -C 10 secrets/staff.htpasswd supervisor1
docker compose --env-file .env.production config --quiet
docker compose --env-file .env.production build
docker compose --env-file .env.production run --rm --no-deps gateway id nginx
```

The last command prints the worker's numeric group ID. Give that group directory traversal and password-file read permissions on the host, for example with `chgrp <gid> secrets secrets/staff.htpasswd`, `chmod 750 secrets` and `chmod 640 secrets/staff.htpasswd`. Keep the private key and environment file owner-only. Recheck permissions after rotations. For rootless Docker, account for UID mapping.

Use usernames with 1–64 letters, digits, dots, underscores or hyphens. Anyone in this password file can read and update all patient records. Set `EXPORT_USERS=supervisor1` or a comma-separated list without spaces to grant bulk export. This limits the download endpoint, not the ability of staff to read individual records. Remove departed staff from both files. Restart after changes. HTTP Basic credentials can remain cached in a browser session. Use named OS sessions with screen locking and close the full browser session on handover. Require an identity-aware gateway with MFA and session termination before using shared or untrusted terminals.

Keep `ALLOW_EXTERNAL_AI=false` unless the provider, model, data handling and retention are approved. To enable, supply a server-only `OPENROUTER_API_KEY`, an approved `OPENROUTER_MODEL`, and set `ALLOW_EXTERNAL_AI=true`. Verify the model supports up to three images with synthetic fixtures before enabling the feature for staff. The API will send document text or complete images to an external service. Local manual registration does not require AI.

## 2. Prepare PostgreSQL

1. Back up the database and test restoring it in an isolated environment. Record the backup, current image digests and configuration revision. Use a dedicated database, private network access and verified database TLS. Do not point the container at localhost for a database on another host. Percent-encode reserved URL characters.
2. Ask the database owner to provision a separate login named `portal_runtime`, assign its secret through the site's secret manager, and enable `pg_trgm`. Use an owner connection only for the next migration step. Ensure the schema is not writable by untrusted accounts.
3. On an admin machine running Python 3.11 with the release dependencies, inject the owner URL as `DATABASE_URL` into the process environment. Run `python src/patients.py` followed by `python scripts/indexes.py`. The first adds missing tables and UUIDs and needs a brief table lock. The second builds indexes concurrently outside a transaction and then collects statistics. Schedule the first run on large tables. Re-running the scripts is safe for the expected schema. They are not a general schema migration system.
4. Grant the runtime role only the operations below on the dedicated database. Check the actual sequence name for pre-existing installations. Remove any inherited administrative privileges.

```sql
GRANT CONNECT ON DATABASE hospital_db TO portal_runtime;
GRANT USAGE ON SCHEMA public TO portal_runtime;
GRANT SELECT, INSERT, UPDATE ON TABLE public.patients TO portal_runtime;
GRANT USAGE ON SEQUENCE public.patients_id_seq TO portal_runtime;
```

5. Configure only the runtime URL in `.env.production`. Test read, insert and edit using synthetic data. Never supply the owner password to the running portal.

## 3. Start privately and verify

```sh
docker compose --env-file .env.production run --rm --no-deps gateway nginx -t
docker compose --env-file .env.production up -d --wait
docker compose --env-file .env.production ps
```

For offline gateway syntax checking, the upstream socket need not be connected. The default address is 127.0.0.1:8443. Resolve the certificate hostname to that address in the test environment. Test using the trusted chain and a real staff account. Curl prompts for the password.

```sh
curl --fail --user reception1 -H 'X-Portal-Request: 1' https://portal.example.org:8443/api/health/db
```

Require 401 without login, a working browser login, 200 on the database probe, successful synthetic registration, filtering, stale-edit rejection, and an Excel download only for authorized staff. The Compose health check measures socket availability only. Monitor the authenticated database probe separately. Validate backups, disk capacity, access revocation, audit retention and peak workload. Keep access behind the approved private network. Set `PORTAL_BIND` to the intended interface and `PORTAL_PORT` in the deployment environment only after sign-off. Never expose Uvicorn directly. The API trusts the identity injected by nginx on the private socket. Do not mount the socket into other services.

## 4. Operations

- Keep credentials out of diagnostics and avoid printing resolved Compose configuration. Audit events contain account, method, route template, status and duration. They do not identify the affected record. Set retention, protected log collection and rotation at the host. Implement record-level change auditing if required before go-live.
- Tune capacity from measured load. One API process allows two simultaneous extractions and one workbook generation. The database pool allows five persistent and three overflow connections. The gateway caps request bodies at 31 MiB, with API checks at 10 MiB per file and 64 KiB for non-upload bodies. It buffers requests before forwarding. Client downloads and uploads use temporary storage. Store host data and backups on encrypted volumes.
- 401 means the gateway needs a valid named login. For 403 check the account, export permissions, AI settings and same-origin portal client. A disabled AI feature leaves manual entry available.
- 409 indicates a duplicate ID or stale edit. Reload the patient before re-entering corrections. For 413 or 422 check document type, dimensions, text and size limits. For 429 wait for active jobs to finish. Check the provider configuration for 502 and database availability for 503. Do not retry writes blindly after a timeout. Search for the saved patient first.
- For an invalid concurrent index, have the DBA inspect its state and rebuild it before retrying. Check GIN pending lists after bulk imports. Retest database timings after major changes.
- On each release rerun the tests, package audits, container scanning and synthetic acceptance checks. Rebuild pinned dependencies regularly. Protect uploaded documents, downloaded workbooks and backups according to the site's retention policy.

## Rollback

Stop admission at the gateway. Preserve the database and collect sanitized diagnostics. Redeploy the previous verified image pair with its matching configuration and authentication controls. The added indexes and UUID column can stay in place for compatible releases. Do not downgrade to an unauthenticated development server. If data restoration is necessary, restore to a separate database, reconcile writes since the backup, validate it, and then switch the connection string with operator approval. Never reset or delete database volumes as a routine rollback.
