# ZAPP Atlas

**Read [ARCHITECTURE.md](ARCHITECTURE.md) first.** It covers how the two
surfaces fit together, how the LinkML schema drives both, and the routing map.
This file is only the things that are easy to get wrong.

## Commands

```sh
just install       # deps for both halves; creates server/.env if absent
just dev-api       # everything on :8000 (HTML, /api, the React client) —
                   # Python and templates hot-reload; the React client does not
just dev-client    # Vite module server on :5173, for React work
just dev-api-hmr   # run alongside dev-client, then open :8000/my-submissions
                   # — NOT :5173
just test          # pytest
just test-client   # the client's unit tests (vitest)
just e2e           # browser tests (Playwright): builds the client, starts the
                   # real server on a throwaway database, and drives it
just api-types     # regenerate the client's API types, and the request examples its
                   # tests are held to, after a route or model changes
just lint          # ruff check + ruff format --check (no changes written)
just fix           # ruff check --fix + ruff format (applies changes)
just build-client  # emit client/dist
just schema        # regenerate code from the LinkML schema
just schema-docs   # build the schema docs site (zappfish.org/ZAPPSchema)
just seed          # reseed the dev database
just extdata       # build the ontology bundle (docker; see extdata/README.md)
```

Client lint/build: `cd client && npm run lint` / `npm run build`.

## Conventions

**Generated code is never hand-edited.** The LinkML schema at
`schema/zebrafish_toxicology_atlas_schema.yaml` is the single source of truth
for the Pydantic models, the SQLAlchemy tables, the client's TypeScript types,
and the client's JSON Schema. Edit the YAML and run `just schema`. Generated
files carry a `DO NOT EDIT` header.

`schema/` is a uv project of its own, holding the YAML and the generators
(`zapp_schema`). LinkML is its dependency, not the server's: the server reads
only what is generated. Two generators import the server (`meta_gen` its
`schema.metamodel` types, `models_gen` its API layout), so `schema/`
installs it as a path dependency.

Two things about that codegen are easy to get wrong:

- **Keep it runnable from a bare `uv sync`.** It once shelled out to `jq`, which
  is not a declared dependency: on a machine without it the recipe truncated the
  client's JSON Schema to zero bytes, and every later run reported "Nothing to be
  done". `.DELETE_ON_ERROR` now removes a half-written target so the next run
  rebuilds it, but the better protection is not reaching for outside tools.
- **The server does not read the YAML.** What it needs of the schema (each
  class's slots, identifier, unique keys and rules, and each enum's values) is
  written to `schema/_gen/meta.py` in the types of `schema/metamodel.py`, and
  read through `schema.meta`. A rule the server could not evaluate stops
  `just schema`.
- **`unique_keys` and timestamps are applied after generation.** `gen-sqla`
  renders neither, so `schema/constraints.py` reads them from `schema.meta` at
  import and attaches them to the generated tables. Declare them in the schema as
  usual; nothing needs restating in Python. Note that a slot does not always
  become a column of the same name — a slot whose range is a class with an
  identifier becomes `<slot>_<identifier>` (`research_group` →
  `research_group_id`, `fish` → `fish_id`), and the slot's own name is a
  relationship to the other row. `column_name` in `schema/view.py` is the one
  statement of that rule.
- **Class-level `rules` reach neither generated validators nor, unaided, the
  client.** `pydanticgen` does not turn a `rule` into a validator, so anything
  declared that way needs a guard in the service too — raise
  `SchemaRuleViolation` and `create_app` answers 422. And a rule with no
  `preconditions` is emitted as a bare `then` with no `if`, which JSON Schema
  ignores; `zapp_schema/json_schema_post.py` hoists those so the client enforces
  them.

**There are no database migrations yet.** `init_db` creates the tables the
models declare and never alters one that exists, so after a schema change a
database made before it no longer matches: delete the dev database
(`server/src/zapp_atlas/db/data/`) and let it be recreated. Nothing is deployed
with data to keep. Once something is, a schema change is not finished until
that database can take it, and that is the time to adopt Alembic.

**Hand-written API code names generated classes and never lists their
fields.** Three classes of the study tree are saved through routes of their
own: a study, an experiment with everything it owns (treatment groups, their
exposure events and observations), and an image. `api/layout.py` names those
resources, and what each one owns is read from the schema, so a slot added to
the YAML is accepted, stored and returned with no Python edit. If you find
yourself copying slot names into a router or service, change the generic code
in `api/tree.py` instead. A new class has to be placed in `api/layout.py`, or
`tests/test_api_layout.py` fails.

**Routes take the row they work on from `api/resources.py`.** `readable(...)`,
`writable(...)` and `private(...)` load it and apply the access rules: writes
need a member of the study's research group, a draft study is hidden from
everyone else, and a study's history is its group's alone.
A route that fetches its own row skips those checks. Tests fail on a write
route that does not require sign-in and on a route that bypasses the loader.

**The client's API types are generated from the server.** After changing a
route or a model, run `just api-types` and commit the result. A test fails
when `client/src/api/openapi.json` is out of date.

**All HTML lives in Jinja templates.** Every document and fragment the app
returns — pages, htmx partials, error states, and the React client's host
document — renders through the shared environment in `html/templating.py`, from
`html/templates/`. Do not build HTML strings in Python: markup belongs where it
can be edited without touching a route.

**The React client renders inside the server-rendered shell.** FastAPI serves
the client's pages from `templates/app.html`, which extends `base.html`, so
React mounts into `#root` and inherits the site header, nav, footer, and
stylesheet. `client/` has no `index.html`; its build is asset-only plus a Vite
manifest, which `html/vite.py` reads, and its JS/CSS is served at `/assets`.
Consequences worth remembering:

- The client's pages share the URL space with the server-rendered ones, so
  there is no catch-all: `html/client_router.py` lists each path the client
  owns. **A new route in `client/src/routes.tsx` needs adding there too**, or
  a direct load of it 404s.
- Server-rendered styles live in `html/static/css/`, split by concern and
  linked from `base.html`: `base.css` (design tokens, reset, shared bits —
  loads first), `layout.css` (header, nav, footer), `components.css` (toast,
  modals), and per-page files (`login.css`, `guidelines.css`). Add a new
  server-rendered page's styles as its own file and link it in `base.html`.
  A React page's styles are bundled with the client and imported by its
  component (`client/src/styles/dashboard.css`,
  `features/submissions/form/form.css`), building on the tokens in
  `base.css`.

**`html/` renders documents, `api/` is read-write JSON.** Keep mutations behind
`/api`.

**Lint and format before committing.** Run `just fix` (or at least `just lint`)
before every commit and **read the ruff output** — don't wave it through. Ruff
uses its full default ruleset (see `server/pyproject.toml` `[tool.ruff]`), so a
warning usually points at a real issue (unused import, blind `except`, a bug
ruff can see); fix the cause rather than reaching for `# noqa`. The QC workflow
runs `ruff check` and `ruff format --check` on every PR and is a required merge
check, so anything you skip locally blocks the PR anyway. Generated `_gen/` code
is excluded and exempt.

## Signing in locally

ORCID needs client credentials. For UI work, set `ZAPP_DEV_AUTH=true` instead:
`/login` grows a button that signs in a fake identity via `POST /auth/dev/login`,
so signed-in states can be built without registering an app. It is off by
default and 404s when off.

**It must never be enabled in production** — it hands a session cookie to anyone
who asks. It *is* enabled deliberately in `fly.preview.toml`, which drives the
per-PR preview apps: ORCID only redirects to pre-registered URIs, so it cannot
work on a per-PR hostname, and a preview is worthless if reviewers have to
bootstrap data by hand before seeing anything. Those apps hold nothing but
throwaway seed data and are destroyed with the PR. Don't "fix" that config.

The fake identity is Josiah Carberry (`0000-0002-1825-0097`) — ORCID's own
canonical sample record, not an invention. Leave it be.

Pages that need to know who is signed in should depend on `get_current_identity`
(`auth/deps.py`) rather than reading the cookie directly.

## Building the editing forms

Start from `client/src/schema/README.md`, and read ARCHITECTURE.md, "The
editing pages". The things that are easy to get wrong:

- **A form's values are the request body.** Fields are registered under the
  schema's slot names (`treatment_groups.0.fish`), so `toBody` makes the body,
  `bodyResolver` checks it against the schema, and a refusal from the server
  lands on the field it names. Do not give a form a shape of its own and
  translate it.
- **A control that holds more than the schema stores keeps the rest to
  itself.** A quantity is a number and a unit, and an age also fills in the
  ZFS stage it falls in. `AgeField` and `useQuantity` hold what was typed
  in component state and give the form only the schema's value. Text they
  cannot read is given as typed, so the schema refuses it and the save stops;
  given as nothing, it would be saved over the stored value. `toBody` throws
  on a key the schema does not have.
- **A folded section or card stays mounted.** It is hidden (`EntryFold`, or
  the `hidden` attribute). Unmounting it drops the values of fields
  registered with `shouldUnregister`, and the next save clears them on the
  server.
- **An experiment is saved whole.** Its page is one form, and its treatment
  groups, exposure events and observations are cards of that form with no save
  of their own. Only an image saves by itself, beneath a saved observation.
  A row left out of a save is deleted, so `toBody` keeps the ids and rows the
  form was given.
- **A save does not reset the form, and neither does a read.** `reset` remounts
  every card. `givenBySave` writes the new ids in place, and the form keeps
  the version it was opened from, which is what a save replaces.
- **Lists of cards go through `useRows`, and values through `useWatch`.**
  `useFieldArray`'s own keys change when a row above is removed. `watch()`
  renders the whole page at every keystroke.
- **A term is sent by its id.** The server checks it against the reference
  bundle and supplies its label (`api/terms.py`); a slot says which ontology
  it draws from with `id_prefixes` in the schema. Tests name only the terms
  in `server/tests/labels_fixture/labels.tsv`, which is also the browser
  tests' bundle: add a term there before a test saves it.
- **Use the schema's names on the page.** It is an "exposure event", as the
  schema and the original form have it.
- **After a route or model changes**, `just api-types` also rewrites the
  request examples the client's tests are held to
  (`client/tests/fixtures/request-examples.json`).

## Current state

The HTML surface is styled (design tokens, header, footer, login page, and a
signed-in header chip). A shared template context processor exposes the
signed-in identity as `current_identity` to every page. The server-rendered
pages are the home page, login, the curation guidelines, and placeholders for
downloads and help. The home page is the public atlas: one record per
phenotype observation set in a published study, read by `html/atlas.py`, with
paging and a grid or list view. Its search, filters, sort and links to a
record's own page are not built yet, so the page leaves them out. A research
group's dashboard is React (see "The editing pages" in ARCHITECTURE.md).
`Fish` is a description (background, alleles with zygosity, injected
reagents); the server sets its ZFIN ids on save by matching the description
against the registry, and a request cannot send them. The names beside the
ids in a description (a background's, an allele's, a gene's) are the
registry's too, whatever a request sends. ZFIN's
registry of fish lines is served read-only at `/api/zfin` from the
extdata bundle. A fish is described in the tank's add dialog and picked
from the tank on an experiment's page; the dialog uses existing elements and
plain controls and has not been designed yet (see ARCHITECTURE.md,
"Reference data for the fish picker"). Every `/api` write
requires a signed-in caller, and the study tree can be written only by members
of the study's research group. In the client, a study's page edits its own
fields and lists its experiments, and an experiment's page saves the
experiment with its treatment groups, exposure events and observations in one
request. Each image of an observation saves on its own. Pairing an image with
control images and copying a treatment group are in the API or wanted, and not
on the page yet. A study starts private
(`status: draft`, visible to its research group only) and is made public, or
private again, from its page.
