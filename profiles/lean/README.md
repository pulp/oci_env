# lean

A density-focused profile for short-lived or parallel Pulp environments (for example multiple
coding agents running scoped functional tests).

## What it does

- Sets `PULP_WORKERS=1`, `PULP_API_WORKERS=1`, `PULP_CONTENT_WORKERS=1`, and `PULP_GUNICORN_RELOAD=false` so each environment boots faster and uses fewer resources
- Caps the `pulp` container with `mem_limit` and `cpus` so parallel stacks do not starve the host

This profile does **not** add sidecars (UI, Kafka, OpenTelemetry, RustFS, etc.). Combine it with
other profiles only when those services are required.

## Usage

```bash
COMPOSE_PROFILE=lean
DEV_SOURCE_PATH=pulpcore
PULP_WORKERS=1
API_PORT=5101
COMPOSE_PROJECT_NAME=agent_example
```

Use `oci-env agent` to allocate ports/project names, then select the environment with `-a`:

```bash
oci-env agent create example --plugins pulpcore
oci-env -a example compose up -d
oci-env -a example poll --attempts 60 --wait 1
oci-env -a example generate-client pulpcore
oci-env -a example generate-client pulp_file
oci-env -a example test -p pulpcore functional -- -k test_crud_repos
oci-env agent destroy example
```

When the code already lives in an AI tool worktree (Cursor `/worktree`, etc.), point at it:

```bash
oci-env agent create example \
  --plugins pulpcore=/path/to/external/worktree
```

`-a` also selects the agent for logs, shells, and service restarts, for example
`oci-env -a example compose logs pulp` and `oci-env -a example prestart`.
Use `oci-env -a example compose down` to stop the stack while keeping its volumes and
configuration. `agent destroy` removes them. `agent ls` lists allocated environments.

## Extra variables

- `PULP_WORKERS`
  - Description: Number of pulpcore workers to start
  - Default: `1`
- `PULP_API_WORKERS`
  - Description: Number of pulpcore-api gunicorn workers to start
  - Default: `1`
- `PULP_CONTENT_WORKERS`
  - Description: Number of pulpcore-content workers to start
  - Default: `1`
- `PULP_GUNICORN_RELOAD`
  - Description: Enable gunicorn auto-reload (`true`/`false`)
  - Default: `false`
- `LEAN_MEM_LIMIT`
  - Description: Memory limit for the `pulp` container (`mem_limit`)
  - Default: `2g`
- `LEAN_CPUS`
  - Description: CPU limit for the `pulp` container (`cpus`)
  - Default: `1.0`

## Notes

- Build the base image once per host (`oci-env compose build`); agent environments reuse it
- Keep `DEV_SOURCE_PATH` minimal (only plugins under test) for faster startup
- Full interactive profiles (galaxy UI, otel, …) remain available for human workflows; use `lean` for parallel agent density
