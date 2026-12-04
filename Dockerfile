# Compile the React editing client with Node and the server's environment
# with uv, then bundle both into a plain Python runtime that serves the API
# and the server-rendered HTML shell the client mounts into.

# --- Client build ---------------------------------------------------------
# Produces client/dist (hashed JS/CSS + .vite/manifest.json). The generated
# schema sources are committed under client/src, so this stage needs only the
# client/ tree — nothing from server/.
FROM node:22-slim AS client-build

WORKDIR /client

# Install dependencies (cached layer) — only the lockfile invalidates it.
COPY client/package.json client/package-lock.json ./
RUN npm ci

# Build the client itself
COPY client/ ./
RUN npm run build

# --- Python dependencies --------------------------------------------------
# Builds server/.venv with uv, which the runtime image then leaves out. The
# venv holds the dependencies only, not the project: it changes only with the
# lockfile, so its layer is reused when the code changes. It is built at the
# path it runs from, since its scripts name their interpreter by absolute path.
FROM python:3.12-slim AS server-deps

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/

WORKDIR /app/server

COPY server/pyproject.toml server/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# --- Python runtime -------------------------------------------------------
FROM python:3.12-slim AS runtime

WORKDIR /app

# The ontology bundle (see extdata/README.md). It is built outside this image
# and must already be in extdata/dist; the deploy workflows put it there, and
# locally `just extdata` does. Copied early because it changes far less often
# than the code. settings.py finds it at /app/extdata/dist.
COPY extdata/dist ./extdata/dist

COPY --from=server-deps /app/server/.venv ./server/.venv
# First on PATH, so `python` in a shell on the machine is the venv's.
ENV PATH=/app/server/.venv/bin:$PATH

# Bundle the built editing client. main.py resolves it at <repo-root>/client/dist
# (parents[2] of the package), which is /app/client/dist here.
COPY --from=client-build /client/dist ./client/dist

# Last, as it changes most often. The project is imported from its source,
# not installed.
COPY server/src ./server/src
ENV PYTHONPATH=/app/server/src

EXPOSE 8080

CMD ["uvicorn", "zapp_atlas.asgi:app", "--host", "0.0.0.0", "--port", "8080"]
