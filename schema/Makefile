LINKML_SCHEMA := zebrafish_toxicology_atlas_schema.yaml
SERVER_GEN := ../server/src/zapp_atlas/schema/_gen
META_OUTPUT := $(SERVER_GEN)/meta.py
MODELS_OUTPUT := $(SERVER_GEN)/models.py
SQLA_OUTPUT := $(SERVER_GEN)/sqla.py
TS_OUTPUT := ../client/src/schema/index.ts
JSON_SCHEMA_OUTPUT := ../client/src/schema/schema.json

# Every recipe here redirects into its target, so a failing command leaves a
# truncated file behind — which make would then consider up to date, silently
# shipping an empty artifact. Delete such targets so the next run rebuilds.
.DELETE_ON_ERROR:

# A generator piped into its post-processor fails the recipe when it fails,
# whatever the post-processor makes of what it was sent.
SHELL := bash -o pipefail

# Files imported by the main schema — a change here must also trigger regen.
SCHEMA_IMPORTS := chemical_enums.yaml

# Each output is rebuilt when its generator changes, as when the schema does.
GEN := src/zapp_schema
# What the server says of how the API divides the model, which shapes its bodies.
API_LAYOUT := ../server/src/zapp_atlas/api/layout.py ../server/src/zapp_atlas/schema/view.py

.PHONY: schema
schema: $(META_OUTPUT) $(SQLA_OUTPUT) $(MODELS_OUTPUT) $(TS_OUTPUT) $(JSON_SCHEMA_OUTPUT)

# What the server reads of the schema, so it needs no LinkML at runtime.
$(META_OUTPUT): $(LINKML_SCHEMA) $(SCHEMA_IMPORTS) $(GEN)/meta_gen.py
	mkdir -p $(@D)
	echo "# GENERATED FILE. DO NOT EDIT." > $@
	uv run python -m zapp_schema.meta_gen $< >> $@
	uv run ruff format --quiet $@

# The API layout it uses reads the schema from $(META_OUTPUT).
$(MODELS_OUTPUT): $(LINKML_SCHEMA) $(SCHEMA_IMPORTS) $(META_OUTPUT) $(GEN)/models_gen.py $(API_LAYOUT)
	mkdir -p $(@D)
	echo "# GENERATED FILE. DO NOT EDIT." > $@
	uv run python -m zapp_schema.models_gen $< >> $@

# The post-processor writes out the joins SQLAlchemy cannot work out for
# itself, and keeps the order of the lists the API layout says have one -- see
# zapp_schema/sqla_post.py.
$(SQLA_OUTPUT): $(LINKML_SCHEMA) $(SCHEMA_IMPORTS) $(META_OUTPUT) $(GEN)/sqla_post.py $(API_LAYOUT)
	mkdir -p $(@D)
	echo "# GENERATED FILE. DO NOT EDIT." > $@
	uv run gen-sqla --declarative --sqla-style 2 $< | uv run python -m zapp_schema.sqla_post $< >> $@

# The post-processor gives identifier aliases their real type -- see
# zapp_schema/typescript_post.py.
$(TS_OUTPUT): $(LINKML_SCHEMA) $(SCHEMA_IMPORTS) $(GEN)/typescript_post.py
	mkdir -p $(@D)
	echo "/*" > $@
	echo "GENERATED FILE. DO NOT EDIT." >> $@
	echo "*/" >> $@
	echo "" >> $@
	uv run gen-typescript $< | uv run python -m zapp_schema.typescript_post $< >> $@

# JSON Schema for the client: runtime validation (Ajv) + type-safe unmarshalling.
# The post-processor injects the "do not edit" notice and makes LinkML's
# unconditional class rules effective -- see zapp_schema/json_schema_post.py.
# Python rather than jq so the codegen needs nothing outside the uv environment.
$(JSON_SCHEMA_OUTPUT): $(LINKML_SCHEMA) $(SCHEMA_IMPORTS) $(GEN)/json_schema_post.py
	mkdir -p $(@D)
	uv run gen-json-schema $< | uv run python -m zapp_schema.json_schema_post $< > $@

# The schema docs served at zappfish.org/ZAPPSchema: gen-doc's pages and the
# diagram page, built by mkdocs into $(SITE_DIR). zappfish.github.io runs this.
DOCS_MD := build/docs
SITE_DIR ?= build/site

.PHONY: docs
docs:
	rm -rf $(DOCS_MD)
	mkdir -p $(DOCS_MD)
	uv run gen-doc $(LINKML_SCHEMA) -d $(DOCS_MD)
	uv run python -m zapp_schema.diagram_gen $(LINKML_SCHEMA) docs/diagram-layout.yaml > $(DOCS_MD)/schema_diagram.md
	uv run --group docs mkdocs build -f docs/mkdocs.yml -d $(abspath $(SITE_DIR))
