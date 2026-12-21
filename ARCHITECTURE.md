# Architecture

ZAPP Atlas is an application for **viewing** and **authoring** zebrafish
toxicological phenotype observations. It has two user-facing surfaces backed by
one FastAPI server and one shared data model:

- **Viewing** — server-rendered HTML, driven by [HTMX](https://htmx.org). Served
  at `/` and the public pages beside it.
- **Authoring** — a React single-page app, served at the paths listed in
  `html/client_router.py` (`/my-submissions`, `/research-groups/…`).

The two share one URL space rather than the client claiming a prefix. Both
halves talk to the same JSON API (`/api/…`) and derive their data shapes from a
single [LinkML](https://linkml.io) schema. Crucially, **both are rendered into
the same HTML shell**: FastAPI serves the document for the client's pages too,
so the React app inherits the site header, nav, footer, and stylesheet rather
than being a separate website that happens to share a domain.

```
                         ┌─────────────────────────────────────────────┐
   browser  ───────────► │  FastAPI app  (server/)                      │
                         │                                               │
    GET /          ──────┼─►  html router  → Jinja2 templates (HTMX)     │
    GET /static/*  ──────┼─►  StaticFiles   → css, vendored htmx.js       │
    GET client pages ────┼─►  client router → app.html (extends base)    │
    GET /assets/*  ──────┼─►  StaticFiles   → client/dist/assets (JS/CSS) │
    /auth/*,/registered ─┼─►  auth router   → ORCID OAuth                 │
    /api/*         ──────┼─►  api routers   → JSON CRUD (SQLite)          │
                         └─────────────────────────────────────────────┘
```

## Repository layout

```
zapp-atlas/
├── schema/            LinkML schema (source of truth), its generators and docs site
├── server/            FastAPI backend
├── client/            React + Vite + TypeScript editing SPA
├── extdata/           Offline build of the read-only reference bundle: ontologies
│                      (served at /extdata) and ZFIN's registry of fish lines
├── Justfile           Task runner (dev, test, seed, docker, GCP deploy)
├── Dockerfile         Container build (Fly.io / Cloud Run)
├── fly.toml           Fly.io config
└── README.md
```

The whole tree is a single git repository.

## Backend (`server/`)

A FastAPI app. Python ≥ 3.12, managed with [`uv`](https://docs.astral.sh/uv/);
build backend is Hatchling (`pyproject.toml`). The package is `zapp_atlas`
(under `server/src/`).

```
server/src/zapp_atlas/
├── main.py            create_app(settings): wires routers, mounts /static and
│                      /assets, lifespan inits DB engine/session + seeds
├── asgi.py            the app uvicorn serves, configured from the environment
├── settings.py        AppSettings (pydantic-settings, ZAPP_ env prefix, .env)
├── html/              Server-rendered HTML: every document the app returns
│   ├── router.py      GET / , /login , /partials/hello (Jinja2)
│   ├── atlas.py       the home page's records: published observations
│   ├── client_router.py  the React client's paths — its host document
│   ├── templating.py  the shared Jinja2 environment (all HTML renders here)
│   ├── vite.py        resolves the client's JS/CSS (dev server or manifest)
│   ├── templates/     base.html (header/content/footer) + pages + partials/
│   └── static/        css/ (the site's stylesheets), fonts, logos, ui.js,
│                      and a vendored htmx.min.js
├── auth/              ORCID OAuth (login, callback, status, logout)
│   ├── router.py      /auth/orcid/* , /registered
│   ├── services.py    OAuth flow helpers, cookie names
│   └── models.py      OrcidIdentity (SQLAlchemy)
├── api/               Read-write JSON API (mounted under /api)
│   ├── deps.py        get_session / get_app_settings dependencies
│   ├── layout.py      which classes the API saves through routes of their
│   │                  own (the "resources"), and what holds what
│   ├── tree.py        stores any resource from its request body, using layout
│   ├── resources.py   loads the row a path names and checks who may use it
│   ├── authz.py       research-group membership checks
│   ├── models.py      hand-written request/response models (groups, history,
│   │                  a study's listing, an experiment's own response)
│   ├── openapi.py     writes the OpenAPI document the client's types come from
│   ├── routers/       studies, experiments, images, research groups, cabinet,
│   │                  fish tank, chemicals (read-only lookups for the
│   │                  chemical picker), and zfin (read-only lookups for the
│   │                  fish picker)
│   └── services/      study_tree.py (create, replace and delete any resource of
│                      the study tree, and store the revision), plus one
│                      module per standalone resource
├── chem/              NodeNorm client + the ChEBI lookup cache
│                      (read side, and the offline tools that build it)
├── db/                Persistence
│   ├── db.py          SQLAlchemy 2.0 engine + session factory
│   ├── init_db.py     table creation
│   ├── revisions.py   StudyRevision: a copy of a study on every save
│   ├── image_storage.py  local-dir or S3-compatible image storage
│   └── data/          SQLite db + uploads (gitignored)
├── schema/            LinkML schema + generated models (see below)
├── reference.py       the term labels and ZFIN records a save is checked
│                      against, as every session carries them
├── sample_studies/    three published studies, as YAML documents
└── seed.py            the dev group and the sample studies, for the dev
                       database
```

### Request surfaces (routing map)

| Path | Handler | Returns |
|------|---------|---------|
| `GET /` | `html` router | the public atlas: records of published studies (`?view=grid\|list&page=N`) |
| `GET /login` | `html` router | HTML login page |
| `GET /partials/*` | `html` router | HTML fragments for HTMX swaps |
| `GET /static/*` | `StaticFiles` | css, vendored htmx |
| `GET /my-submissions`, `GET /research-groups/…` | `client` router | HTML shell hosting the React SPA (signed-out callers go to `/login`) |
| `GET /assets/*` | `StaticFiles` | the client's built JS/CSS |
| `/auth/orcid/*`, `GET /registered` | `auth` router | ORCID OAuth + status |
| `POST /auth/dev/login` | `auth` router | dev-only fake sign-in (see below) |
| `/api/{studies,experiments,images}` | `api` routers | the study tree's three resources (see below) |
| `/api/studies/{id}/revisions` | `api` studies router | a study's history, for its research group |
| `/api/research-groups/…` | `api` routers | groups, members, chemical cabinet, fish tank |
| `/api/chemicals/{autocomplete,normalize,vehicle-info}` | `api` chemicals router | read-only chemical lookups (NodeNorm + ChEBI cache) |
| `GET /api/zfin/{stages,wildtypes,status}`, `GET /api/zfin/alleles?q=`, `GET /api/zfin/{alleles,genotypes,fish}/{id}` | `api` zfin router | read-only ZFIN lookups from the bundle's `zfin.db` (503 without it) |
| `POST /api/zfin/resolve` | `api` zfin router | the registered ZFIN genotype and fish a described fish corresponds to |
| `GET /extdata/manifest.json` | `extdata` router | the ontology bundle's hash and versions (not cached) |
| `GET /extdata/<hash>/*` | `extdata` router | ontology files for the client, immutable per hash |
| `GET /health` | `main` | `{"status":"ok"}` |

There is no catch-all for the client: `html/client_router.py` registers each
path in `client/src/routes.tsx` by name, so the two lists must agree. A path
React knows but the server does not 404s on a direct load; one the server
serves but React does not renders an empty page.

If the client is neither built nor pointed at a dev server, its pages return a
503 page explaining how to start it — a missing build is a setup problem, not a
404.

### The study tree: three resources

A study contains experiments. An experiment contains treatment groups, and a
group holds the exposure events its fish went through beside the observations
made of them. An observation has images.

```
Study
└── Experiment[]
    └── TreatmentGroup[]
        ├── ExposureEvent[]
        └── Observation[]
            └── Image[]
```

Three of those classes are **resources**, saved through routes of their own:

| Resource | Create | Read / delete | Replace |
|---|---|---|---|
| Study | `POST /api/studies` | `/api/studies/{study_id}` | `PUT`, the study's own fields |
| Experiment | `POST /api/studies/{study_id}/experiments` | `/api/experiments/{experiment_id}` | `PUT`, everything it owns |
| Image | `POST /api/observations/{observation_id}/images` (multipart) | `/api/images/{image_id}` | `PUT`, its description |

- A request body carries the resource's own fields and everything it owns, and
  never the resource beneath it. An experiment's body holds its treatment
  groups with their exposure events and observations, so a whole experiment
  is created in one request. An observation's images are uploaded afterwards,
  under the id the experiment's response gives it.
- An experiment's body always lists its treatment groups, and each group its
  exposure events and observations, if only as `[]`. Each list is stored and
  returned in the order it was given.
- `PUT` replaces a resource with what the body says. A value the body leaves
  out is cleared. The resources beneath are not touched: a study's
  experiments, an observation's images.
- An experiment's `PUT` keeps the ids of its treatment groups, exposure events
  and observations. An entry that carries the `id` of a row its list holds
  changes that row in place, an entry without one is a new row, and a row no
  entry names is deleted with everything in it. An id is good only in the
  list it was read from. Everything else a row owns (a fish, a stressor, a
  phenotype) is a value of that row with no id of its own in the API, and is
  stored again on every save.
- An experiment counts its saves as `edit_version`, returned by its own
  routes and not by its study's. Its `PUT` and `DELETE` take the count the
  caller last read in an `If-Experiment-Version` header: 428 without it, 412
  if the experiment has been saved since. An accepted `PUT` adds one, whether
  or not it changed anything. An image's routes do not count.
- A `PUT` never deletes an image. One that leaves out an observation holding
  images, or a group that has one, is refused with 409 and
  `{"code": "images_would_be_deleted", "observation_ids": [...]}`. The images
  are deleted by their own route first, or the whole experiment is deleted.
- An image's `control_images` are not part of an experiment's body, and a
  `PUT` leaves them as they are. One that would leave an image beside one it
  may not be compared against (its group is no longer a control, or the
  observation now names other controls) is refused with 409 and
  `{"code": "control_pairing_invalid", "pairings": [{"image_id": ...,
  "control_image_id": ...}]}`.
- `DELETE` takes everything beneath the resource with it, including the files
  of its images.
- `GET /api/studies/{id}` returns the whole tree. `GET /api/images/{id}`
  returns the file itself.
- `GET /api/studies` lists summaries, optionally for one research group.
- A body the schema's rules refuse is answered 422, and each problem says
  where it is with a `loc` such as
  `["body", "treatment_groups", 2, "exposures", 0, "stressors", 0, "chemical_id"]`.
  That holds for a check the server makes itself (a term the reference data
  does not have, a rule about several fields) as for one Pydantic makes. A
  rule about several fields is placed at the object that holds them.
- An observation names the groups it is compared against (`controls`) and an
  image the control images it is paired with (`control_images`). Both are
  links to rows that exist in their own right, not parts of the row that
  names them.
- A control is a treatment group of the same experiment that has a
  `control_type`, named by its id. A group the request itself creates has no
  id yet, so its entry gives itself a key below zero (`"id": -1`) and
  `controls` names that. The key means nothing outside the request: the
  response carries the ids the database assigned. No other new row takes an
  `id`.
- A control image is an image of a control group of the same experiment, other
  than the image's own group, named by its id. Once the image's observation
  names controls, it is an image of one of those. An upload sends
  `control_images` as a form field for each id, and an image's `PUT` as a
  list; either gives the whole set, and naming none clears it. Both links
  read back as ids in ascending order. `api/controls.py` makes them.
- Deleting an image that others name as a control image is refused with 409
  and `{"code": "image_referenced", "referenced_by": [...]}`. With
  `?remove_references=true` it is deleted and every image naming it at that
  moment is unpaired from it, in the one save.

`api/layout.py` is the only hand-written statement of this structure. It names
the resources and the classes outside the study tree. What a resource owns,
what it refers to, where it stops and what holds what are read from the LinkML
schema. `api/tree.py` stores a resource by going through those slots, so no
slot is named in Python. The routers are written by hand, but they only name
the generated models and never list fields.

These tests keep the hand-written parts consistent with the schema:

| Problem | Test that catches it |
|---|---|
| A class is added to the schema but not placed in the layout | `tests/test_api_layout.py` |
| A resource is missing a route, or a route takes the wrong model | `tests/test_api_routes.py` |
| The save code drops a slot, or leaves rows behind | `tests/test_api_tree.py` (bodies built from the schema) |
| A write route does not require sign-in | `tests/test_api_routes.py` |
| The client's API types are out of date | `tests/test_api_openapi.py`, and a CI check on the generated types |
| The client rejects a body the server accepts | `client/tests/request-examples.test.ts`, against examples the server writes (`tests/test_request_examples.py` keeps them current) |

### Who may read and write

- Writing anywhere in the tree requires a signed-in member of the research
  group the study belongs to: 401 when signed out, 403 from another group. Every study
  belongs to a group.
- Anyone may read a published study.
- A draft study (`status: draft`), with everything under it including its
  images, is visible only to its group. Anyone else gets a 404, the same as
  for a record that does not exist, on write routes too.
- A study's history is visible only to its group, published or not.

A route gets the row it works on from `api/resources.py` (`readable` /
`writable` / `private`), which loads it and applies these rules using the
study that contains it. Do not fetch a row in a route directly.

### History

Every create, replace and delete of a resource stores a copy of the whole study
in `StudyRevision`, numbered from 1, with the ORCID of whoever made the change.
The table is written by hand in `db/revisions.py` and is not part of the LinkML
schema.

A study's history is read by members of its research group only, published or
not (`private` in `api/resources.py`). Publishing a study makes the study as it
stands public, not the saves that led to it: a revision made while it was a
draft may hold what was taken out before publication. Everyone else gets 404
from both history routes.

### Persistence

SQLite via SQLAlchemy 2.0. `create_app` is given its settings and engine, and
its lifespan sets up the database and yields the settings, the session factory
and the reference data as lifespan state (`AppState` in `api/deps.py`), which
each request receives as `request.state`. Nothing is stored on the app itself.
Request handlers get a session via the `get_session` dependency. Every session
carries the reference data as its `info`.

A request that may change something (anything but a GET) gets a session whose
transaction begins with SQLite's write lock (`BEGIN IMMEDIATE`), before the
caller is looked up or a row is loaded. Saves therefore take turns, and what
one checked is still true when it writes. A save waits up to 30 seconds for
the lock and is answered 503, to be sent again, if it cannot have it. A GET
reads one state of the database in a transaction of its own, without the lock.

Every save is one transaction. For the study tree the rows, the study's new
revision and the response are all made before the one commit. Elsewhere a
row keeps what it held when its session commits (`expire_on_commit=False`),
so the response is made from it without reading it back.

An upload writes the image's file inside that transaction, after the row has
its id and before the commit, so a write the storage refuses leaves no row. A
commit that fails afterwards leaves a file no row names; nothing serves it,
and the next upload given that id writes over it.

Unless `ZAPP_SKIP_SEED` is set, startup seeds the database (`seed.py`, also
`just seed`): a research group for the dev identity with a tank and a
cabinet, and three sample studies. A sample study is a YAML document of a
study with its experiments, each built as a request's body is, so it is
checked against the reference data and saved with a revision. Without the
bundle the sample studies are skipped with a warning. One whose publication
is already stored is left as it is.

Images are stored either on the local filesystem
or in an S3-compatible bucket, selected by settings. Either is private: an
image's file is reached only through `GET /api/images/{id}`, which applies the
study's read rule and then sends the file or, from a bucket, redirects to a
URL signed for a minute. The bucket itself must not be publicly readable, and
the upload directory is not one the app serves. All configuration is
environment-driven (`ZAPP_`-prefixed, see `settings.py` / `server/.env.default`).

## Schema and code generation — the single source of truth

The data model is defined once, in LinkML:

```
schema/zebrafish_toxicology_atlas_schema.yaml
```

Everything else is **generated** from it (`schema/Makefile`, run by `just
schema`). `schema/` is a uv project of its own: LinkML and the generators
(`zapp_schema`) live there, and the server depends on neither. The server's
outputs below are under `server/src/zapp_atlas/`.
Generated files carry a `GENERATED FILE. DO NOT EDIT.` header — edit the YAML
and regenerate, never edit the outputs.

| Output | Generator | Used by |
|--------|-----------|---------|
| `schema/_gen/meta.py` | `meta_gen.py` (custom) | what the server reads of the schema: each class's slots, identifier, unique keys and rules, and each enum's values |
| `schema/_gen/models.py` | `models_gen.py` (custom) | request/response validation: the Pydantic models, plus the API's `Input` variants |
| `schema/_gen/sqla.py` | `gen-sqla` + `sqla_post` | ORM tables |
| `client/src/schema/index.ts` | `gen-typescript` + `typescript_post` | React app's types |

```sh
just schema                   # regenerate these after editing the YAML
```

The schema's docs site, published by zappfish.github.io at
zappfish.org/ZAPPSchema, is built here too (`just schema-docs`): `gen-doc`'s
pages plus a diagram page, drawn as `schema/docs/diagram-layout.yaml` lays it
out. Every concrete class has to be drawn or excluded there, so a new class
fails `schema/tests/test_diagram_gen.py` until it is placed.

The API returns LinkML's own model of a class, read from ORM rows; the same
model is what a study's revisions are recorded as. A number in it is finite,
since JSON could not return any other. The custom generator adds an
`Input` variant, which is what the API accepts, for each class whose body
differs from that model. It has the slots the layout says a body carries, so
no resource beneath and nothing the server sets. Two things in it are the
API's own rules, not the schema's, and both come from `RECONCILED` in
`api/layout.py`, the rows that keep their ids from one save to the next: a
list of such rows is required, and each entry may give its `id`. A row
elsewhere is named by a strict id (`schema/ids.py`). A response
that is not a class as the schema has it is modelled by hand in
`api/models.py`: `StudySummary` is a study without its experiments, for
listing, and `ExperimentOut` is an experiment with its `edit_version`, the
count of its saves, which the experiment's own routes return and a study's
tree does not.

Two more generated files come from the running API, not from the schema:
`client/src/api/openapi.json`, the server's OpenAPI document, and
`client/src/api/openapi.d.ts`, the TypeScript types generated from it. The
client's API types (`client/src/api/types.ts`) are aliases of these.

```sh
just api-types                # regenerate both after changing a route or model
```

The thin wrappers `schema/{meta,models,sqla}.py` re-export the `_gen/`
modules so application code imports a stable path.

### Types across the boundary

The LinkML schema generates **two** client artifacts, and the editing client
uses both:

- `client/src/schema/index.ts` — TypeScript `interface`s and string `enum`s
  (`Study`, `Experiment`, `Fish`, `SeverityEnum`): the compile-time shapes.
- `client/src/schema/schema.json` — the same model as JSON Schema: the runtime
  constraints, compiled with [Ajv](https://ajv.js.org).

On top of those sit a few small generic helpers — no per-entity code is written
by hand:

| File | What it provides |
|------|------------------|
| `bodies.ts` | `Body<Class>`, `validateBody`, `toBody`, `sameBody`: what the API accepts for a class |
| `document.ts` | `schemaDocument` — `schema.json`, typed once |
| `variants.ts` | `toInputSchema`: the schema without the `id` a body does not have |
| `validation.ts` | `compile`: an Ajv validator for one class |

`client/src/schema/README.md` is the guide for building the form against these,
and is the right starting point for whoever writes the editor.

The server (Pydantic) remains the **authority** on validation — client-side
checks exist to give the form immediate feedback, not to be trusted. Because the
generated interfaces are plain data and field names are already snake_case
(matching the wire format), submitting to the API is just `JSON.stringify(payload)`
— no serialization layer needed.

## Frontend

### Viewing surface (HTMX) — in `server/src/zapp_atlas/html/`

Server-rendered with Jinja2. `base.html` is the single layout
(header / `<main>` content / footer); pages extend it; HTMX fragments live in
`templates/partials/`. Styles are in `static/css/`, split by concern and all
linked from `base.html`; `static/ui.js` holds the small UI behaviours every page
shares (menus, modals). htmx is vendored in `static/` rather than loaded from a
CDN.
This surface needs no build step.

### Authoring surface (React) — `client/`

A from-scratch React 19 + Vite + TypeScript app.

```
client/
├── src/
│   ├── main.tsx        the Vite entry; mounts <App/> into #root
│   ├── routes.tsx      the client's pages, by path
│   ├── api/            calls to /api, their query hooks, and the generated
│   │                   OpenAPI types
│   ├── features/       the pages: dashboard, research groups, studies, and
│   │                   the experiment form under submissions/form/
│   ├── problems.ts     what is wrong with a request body, in one shape
│   └── schema/         generated types + JSON Schema + the form toolkit
├── tests/              unit tests (vitest), with the request examples the
│                       server writes
├── e2e/                browser tests (Playwright)
├── vite.config.ts      base '/', '@'→src alias, manifest build
├── tsconfig.json       strict; verbatimModuleSyntax + noUnused*; target es2023
├── tsconfig.node.json  Node typing for vite.config.ts (editor only)
└── eslint.config.js    flat config: typescript-eslint + react-hooks/react-refresh
```

**There is no `index.html` here.** The HTML document comes from the server
(`html/templates/app.html`), in both dev and production, which is what lets the
SPA sit inside the shared shell. Consequences:

- The build is **asset-only**: `rollupOptions.input` is `src/main.tsx`, and
  `build.manifest` is on so the server can find the hashed filenames.
- **`base: '/'`** so those asset URLs resolve under `/assets/`, shared by
  every page the client renders.
- **No `/api` dev proxy is needed** — the page is served from the FastAPI
  origin, so `/api` requests already land on the backend.
- Scripts are `dev`, `build`, `lint`. (`preview` was removed: it served a
  standalone `index.html` that no longer exists.)

### The editing pages

Each save is one request:

| Page | Saves | Lists |
|---|---|---|
| A research group | its tank, cabinet and members, each through a dialog | its studies |
| A study (`features/groups/StudyDetail.tsx`) | the study's own fields, in a dialog | its experiments |
| An experiment (`features/submissions/form/ExperimentForm.tsx`) | the experiment, with its treatment groups and everything in them | |

The experiment's page is one form with one Save button. Its treatment groups
are cards (`TreatmentGroupCard.tsx`), the controls among them in a section of
their own, and each holds its fish, its rearing, and cards for its exposure
events and its observations. Adding or removing one changes the form, and
nothing is stored until the experiment is saved.

An image is the exception. `ImageCard.tsx` is a form of its own inside an
observation's card, since a file is uploaded by itself, and to an observation
that has an id. Neither save sends what the other form holds.

`ExperimentForm.tsx` reads the experiment, and `ExperimentEditor.tsx` edits
what was read:

- A save replaces the version the form was opened from or last saved as, and
  sends that version's number. A later read of the experiment, such as the one
  that follows an upload, changes neither the form nor that number. A save over
  someone else's is refused (412), and the page offers to read the experiment
  again.
- A save does not reset the form, which would make every card anew and drop a
  chosen file. `givenBySave` (`draft.ts`) writes the ids of new rows into the
  values in place.
- A new treatment group has a negative number for an id until it is saved, so
  that an observation can name a new control in `controls`.
- `useRows` (`rows.ts`) lists the rows of a list, with keys that stay with
  them when a row above is removed.

A form's values are the body it sends. Fields are registered under the
schema's slot names, so three generic pieces do the rest, with no code per
class:

- `toBody` (`schema/bodies.ts`) makes the body from the form's values, or
  from a record as it was read. It leaves out what the schema marks
  `readOnly`, which is every slot the server sets, and whatever is blank. The
  ids of treatment groups, exposure events and observations are kept, as are
  blank ones of these and empty lists of them: leaving one out of a save
  deletes it.
- `bodyResolver` (`problems.ts`) checks that body against the JSON Schema as
  the form is filled in, and puts each problem on its field. A check the
  schema cannot make, such as an end stage preceding a start stage, is passed
  to it as a function.
- `showProblems` puts a 422's problems on the same fields. The server decides
  what is accepted; the client's check is for early feedback.

Where a control takes more than the schema stores, it keeps the rest in its
own state and gives the form the schema's value: `AgeField` takes an age and
fills in the stage it falls in, by the table the server serves, `useQuantity`
takes a number and a unit and holds a quantity, and an image's `Measure` holds
the two as the one text its slot stores. Text one of them cannot read is given
to the form as typed, so the schema refuses it and the save stops. An image's
file is not a field at all: it is handed to the card, which uploads it beside
the fields.

A folded section or card is hidden, not unmounted, so the form keeps what was
entered in it. When the form's own check stops a save, the line beside the
Save button says so (`refusal` in `problems.ts`), since the problem may be on
a field that is folded away.

## How the two halves wire together

In both modes FastAPI renders the client's document; only the source of the
client's JS/CSS changes. `html/vite.py` decides which:

- **In production:** one FastAPI process serves everything. `npm run build`
  emits `client/dist/assets` plus `.vite/manifest.json`; the server reads the
  manifest for the hashed filenames and serves the files at `/assets`.
- **In development:** two processes, but **you browse only one**. uvicorn serves
  everything on `:8000` — including the client's pages. Vite runs on `:5173`
  purely as a module server, and `ZAPP_VITE_DEV_SERVER=http://localhost:5173`
  tells the template to point its `<script>` tags there, so HMR works.

> Open `http://localhost:8000/my-submissions` — **not** the Vite port. Vite serves no
> HTML; hitting `:5173` directly gets you nothing useful.

## Dev workflow

```sh
# One-time setup: installs both halves and creates server/.env
just install

# Working on the HTML pages only
just dev-api                           # http://localhost:8000

# Working on the React editing client (two terminals)
just dev-client                        # Vite module server on :5173
just dev-api-hmr                       # uvicorn, pointed at Vite
#   → open http://localhost:8000/my-submissions  (NOT :5173)

just test          # pytest
just test-client   # the client's unit tests (vitest)
just e2e           # browser tests (Playwright) against a real server, with a
                   # zfin.db built from server/tests/zfin_fixture in place of
                   # the bundle, so they run where no bundle is installed
just seed          # reseed the dev database
just build-client  # emit client/dist for production-style serving
just extdata       # build the ontology bundle into extdata/dist (docker)
```

The reference bundle is built offline from pinned upstream releases, never at
runtime: ZP and ZFA as OBO JSON for the client, `labels.db`, a CURIE ->
label table the server reads through `zapp_atlas/labels.py`, and `zfin.db`,
ZFIN's registered alleles, genotypes, fish and wild-type lines, read through
`zapp_atlas/zfin.py`. Without it the app still runs, but `/extdata` answers
404, label lookups fall back to the CURIE, `/api/zfin` answers 503, and so
does any save that names an ontology term, since there is nothing to check
the term against. See [extdata/README.md](extdata/README.md).

### Terms a request names

A request says which ontology term it means by the term's CURIE, and the
server checks it (`api/terms.py`). The schema declares which ontology a slot
draws from, as `id_prefixes`: on a slot that holds a CURIE (`chemical_id` is
a ChEBI term), or on a class of shared term rows (`PhenotypeTerm` is a ZP
term, `ExposureType` an ECTO term). A CURIE with another prefix is refused,
and so is one `labels.db` does not have. A term's label is the bundle's: what
a body sends for it is not used, and a stored term's label is brought up to
date when it is next named.

A shared term has one row, which every study that names the term shows, so
its label must never be a request's wording. The bundle therefore has to
carry every ontology the schema names. A term of one it lacks is refused.

A developmental stage is such a term: a stage slot holds one of ZFIN's stages
by its ZFS id. `zfin.db` has each stage's hours post fertilization, served at
`GET /api/zfin/stages`. The form takes a time and stores the stage it falls
in, and the server refuses an exposure whose end stage is before its start
stage (`api/stages.py`), a rule about two slots that the schema cannot
state. It refuses one whose end age is before its start age too, whatever
units the two are in: a month is counted as 30 days and a year as 365.

### Reference data for the fish picker

`Fish` is the curator's description of a line, not a ZFIN-keyed record: a
wild-type background (`background_zfin_id`, `background_name`), mutant and
transgenic alleles with their zygosity, injected reagents (in the model, not
yet in the form), and `line_description` for anything else. `fish_zfin_id`
and `genotype_zfin_id` are set by the server each time a fish is saved, by
matching the description against ZFIN's registry (`api/fish.py`); a fish
without them is one ZFIN has not registered, or one with an allele ZFIN does
not have. The same step names the fish's parts: a background, allele, gene,
construct or reagent given by its ZFIN id takes the name the registry has
for it, whatever the request sent, and an id the registry does not have is
refused. A part described without an id keeps the name it was given. With no
`zfin.db`, a fish that names any id is not stored (503). The schema marks the two slots `readonly`, which keeps them out of
request bodies: the layout sorts such a slot as `DERIVED`.
Each experiment and tank entry owns its own `Fish` row, built by the generic
save path like any other owned part. The alteration and zygosity enums carry
SO and GENO terms as meanings, which is how a ZFIN record's SO id maps to an
enum value.

A line is described in the fish tank and picked from it on an experiment's
page, the way a chemical is added to the cabinet and picked from it. The
tank's add dialog (`features/groups/AddFishForm.tsx`, around
`features/fish/FishBuilder.tsx`) takes a wild-type background, alleles found
by symbol, gene or construct fragment (`AlleleSearch`), and a zygosity for
each (`AlleleCard`); as the description changes it calls `resolve` and shows
the result as a line of text. The form's fish section
(`sections/FishSection.tsx`) picks a tank entry or opens the same dialog.
Helpers for building the body and wording the cards are in
`client/src/fish.ts`. The dialog uses existing elements and plain controls
and has not been designed yet.

The fish form is meant to work by description: the curator picks a wild-type
background, adds alleles by typing a symbol or gene and setting zygosity
(later, injected reagents too), and the form asks ZFIN's registry whether a
fish with exactly that description exists. Ids attach silently; "none
registered" is a real answer. `/api/zfin` serves that flow from `zfin.db`:
`wildtypes` for the background list, `alleles?q=` for the autocomplete,
`resolve` for the match (exact identity, as ZFIN's own records are keyed;
"unknown" zygosity is a value, not a wildcard; several genotypes can match
because ZFIN records a background for only a third of them, and the response
says so), and the by-id routes to show a saved fish's ZFIN details again.
Responses use ZFIN's own vocabulary (SO ids, its zygosity words) rather than
the schema's enums, so the lookup surface does not move when the data model
does; `resolve` takes and returns the `Fish` slot names.

Schema regeneration after editing the LinkML YAML: `just schema`.

### Signing in locally

ORCID login needs client credentials, which `.env.default` leaves blank. For UI
work you usually don't want to register an app at all — set `ZAPP_DEV_AUTH=true`
and `/login` grows a form that signs in a fake identity via
`POST /auth/dev/login`, so the signed-in states can be built and inspected
without ORCID.

`ZAPP_DEV_AUTH` is off by default, the route 404s when it is off, and it
**must never be enabled in a deployment** — it hands a session cookie to anyone
who asks. To exercise the real flow, register a sandbox app at
`sandbox.orcid.org` and point `ZAPP_ORCID_BASE_URL` at it.

## Deployment

Containerized via `Dockerfile`. Targets: **Fly.io** (`fly.toml`) and **GCP Cloud
Run** (the `gcp-build` / `gcp-deploy` / `gcp-ship` recipes in the `Justfile`,
with the SQLite DB and uploads on a mounted Cloud Storage volume).

Fly deploys come from GitHub releases (`.github/workflows/fly-deploy.yml`). A
full release deploys to production (`fly.toml`) and to beta (`fly.beta.toml`);
a prerelease deploys to beta only. Beta signs in with ORCID and starts with no
seed data. It has no volume: its database is on the machine's root filesystem,
which is kept while the machine idles down and replaced on every deploy, so
beta starts empty with each release. Pull requests labelled `preview` get
their own apps (`fly.preview.toml`, `.github/workflows/preview.yml`), with
development sign-in and seed data that resets whenever the machine stops.

The deploy workflow passes the release's tag, discussion URL and prerelease
flag to the app (the `release_*` settings). On a prerelease, every page shows
a banner that links to the discussion.

The image includes the ontology bundle from `extdata/dist`, so a local image
build needs `just extdata` first. The deploy workflows download it from the
GitHub release `extdata-<hash>` for the current inputs, which
`.github/workflows/extdata.yml` publishes when `extdata/` changes on main.
See [extdata/README.md](extdata/README.md#deployment).

## Conventions and current state

- **Generated code is never hand-edited.** Edit the LinkML YAML, run
  `just schema`. Generated files are marked with a `DO NOT EDIT` header.
- **`html` = HTML documents, `api` = read-write JSON.** Keep the boundary clean:
  page rendering in `html/`, mutations behind `/api`.
- **All HTML renders through Jinja.** Every user-visible document and fragment —
  pages, HTMX partials, error states, and the SPA's host document — goes through
  the shared environment in `html/templating.py` and lives under
  `html/templates/`. Don't build HTML strings in Python; markup belongs in
  templates where it can be edited without touching routes.
- **The site's stylesheets are in `html/static/css/`**, linked from `base.html`
  and therefore in effect on the client's pages too: `base.css` (design tokens,
  reset, shared bits; loads first), `layout.css` (header, nav, footer),
  `components.css` (toast and modals), and one file per server-rendered page
  (`login.css`, `guidelines.css`). Shared tokens, typography, and the
  header/nav/footer belong there so both surfaces stay consistent. The client
  bundles its own styles with Vite, and they apply only to the pages it
  renders: `client/src/styles/dashboard.css`, imported by the dashboard shell,
  and `features/submissions/form/form.css`, by the experiment form. Both build
  on the tokens in `base.css`; the form adds its own spacing scale and field
  colours.
- Every `/api` write requires a signed-in caller, and writes to the study tree
  require membership of the study's research group. A test fails if a write
  route is added without that.
