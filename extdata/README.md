# extdata

Read-only reference data the app ships: ontology files and ZFIN's registry
of fish lines, built offline from pinned upstream releases. Nothing here is
built at runtime, and none of it lives on the app's persistent volume.

```sh
just extdata                      # build dist/ (needs docker and uv)
make -C extdata dist/zfin.db      # just the ZFIN part (needs only uv)
```

The first build downloads the ROBOT image and the sources, and takes a few
minutes. The app finds the bundle at `extdata/dist`
(`ZAPP_EXTDATA_DIR` overrides that); without it, `/extdata` answers 404 and
nothing else is affected.

## What is in the bundle

| File | From | Used by |
|---|---|---|
| `zp.json`, `zp.json.gz` | ZP's ZAPP subset | client: phenotype picker |
| `zfa.json`, `zfa.json.gz` | ZFA | client: phenotype picker (anatomy) |
| `zfin_counts.tsv` | ZP's `fish_to_phenotype.tsv` | client: sorting by ZFIN usage |
| `labels.db` | ZP, ZFA (same filtered OWL as the JSON), ChEBI lite, ECTO's base file, ZFIN's stages | server: label lookups, and checking the terms a request names |
| `zfin.db` | six ZFIN bulk downloads | server: fish and stage lookups (`/api/zfin`) |
| `manifest.json` | | everything: versions, sizes, checksums |

An ontology's JSON and its rows in `labels.db` come from one filtered OWL
file, so the client and server always agree on which terms exist. Filtering
keeps only what the phenotype picker reads: labels, definitions, synonyms,
and the relationships its hierarchies are built from (`is_a`, plus `part_of` for ZFA
and `UPHENO:0000003` for ZP). Obsolete terms and logical axioms are dropped.

Two ZP-specific steps:

- **ZAPP preferred labels.** A term's label is replaced by its ZAPP preferred
  label (the exact synonym annotated `OMO:0002001` -> ZAPP); the original
  label is kept as a synonym. See `sparql/zapp-preferred-label.ru`.
- **ZFIN counts** are the number of curated rows per ZP term in
  `fish_to_phenotype.tsv`, with no rollup to ancestors. They live in their own
  file rather than in the ontology.

`labels.db` is a single `term (id, label)` table keyed by CURIE; the server
reads it through `zapp_atlas/labels.py`. Terms without a label are left out
(including ChEBI's obsolete terms, which have none), and callers fall back to
the CURIE.

The server refuses a term the table does not have, so the table has to hold
every ontology the schema names with `id_prefixes`. ECTO is there for that
reason alone: an exposure type is an ECTO term. Its obsolete terms carry
labels, unlike ChEBI's, so they are removed before the labels are exported.

## ZFIN

`zfin.db` holds what a curator's description of a fish is matched against:
ZFIN's registered alleles (with their genes and constructs), genotypes (with
each allele's zygosity, and the parents' where ZFIN records it), fish (a
genotype plus any injected morpholino / CRISPR / TALEN reagents), wild-type
lines, and the backgrounds genotypes are kept on. Ids are CURIEs
(`ZFIN:ZDB-ALT-…`). Allele search runs on an FTS5 table over symbols, gene
symbols and construct names. It also holds ZFIN's developmental stages with
the hours post fertilization each covers, which the client uses to turn a
time into a stage and the server to order two stages. `scripts/zfin_db.py`
documents the six input files column by column.

ZFIN refreshes https://zfin.org/downloads in place, so the files are taken
from the dated archive instead (`ZFIN_DATE` in `sources.mk`; the archive
at https://zfin.org/downloads/archive has every day since 2012). Updating
means setting a newer date and rebuilding. If an old date ever stops
resolving, the published bundle release is unaffected; only a rebuild needs
a newer pin.

## Temporary workarounds

All three are upstream ZP bugs. The first two have workarounds, marked
`TEMPORARY` where they live; remove them once a ZP release fixes them.

- The ZAPP subset is missing its `UPHENO:0000003` edges, so the build adds
  them with the uPheno ROBOT plugin (`UPHENO_PLUGIN_URL` in `sources.mk`, and
  the first step of the `zp.owl` rule in the `Makefile`).
- Some ZP terms carry two ZAPP preferred labels; the alphabetically first wins.
- Many ZP terms carry two definitions; the OBO JSON keeps one of them. There
  is no workaround for this.

## Versioning

Every input is pinned in `sources.mk` (and the ROBOT image in the `Makefile`).
Never point one at a "latest" URL: the bundle is named by a hash of the files
that define it (`./hash.sh`), so an input that changed behind a stable URL
would change the data without changing its name.

To update a source, change its pin and rebuild. The hash changes with it.

## Deployment

The bundle is published as a GitHub release, `extdata-<hash>`, holding a
tarball of `dist/` and its `manifest.json`. The extdata workflow
(`.github/workflows/extdata.yml`) is the only thing that publishes one
(`ci.sh publish`). It runs when anything under `extdata/` changes on main,
and can be started by hand. When the release for the current hash already
exists it stops there, so the upstream sources are downloaded once for each
set of pins. These releases are never marked "Latest", and the deploy
workflow ignores them.

The app's Docker image copies the bundle from `extdata/dist`, and the
workflows put it there before `flyctl deploy`:

- **Deploys** download the release for their hash (`ci.sh fetch`), and fail
  if there is none. Right after a change here is merged, the extdata
  workflow may still be running; rerun the deploy once it is done.
- **Previews** download it too, or build it when the PR changes the files
  above and no release holds its hash (`ci.sh build`). They cache what they
  build by hash, so later pushes to the same PR don't rebuild it, and they
  never publish.

`ci.sh fetch` works locally as well, with `gh` signed in, and saves building
a bundle that is already published.
