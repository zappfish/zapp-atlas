SCHEMA_DIR := src/zapp_atlas/schema
LINKML_SCHEMA := $(SCHEMA_DIR)/zebrafish_toxicology_atlas_schema.yaml
META_OUTPUT := $(SCHEMA_DIR)/_gen/meta.py
PYDANTIC_CRUD_OUTPUT := $(SCHEMA_DIR)/_gen/pydantic_crud.py
SQLA_OUTPUT := $(SCHEMA_DIR)/_gen/sqla.py
TS_OUTPUT := ../client/src/schema/index.ts
JSON_SCHEMA_OUTPUT := ../client/src/schema/schema.json

# Every recipe here redirects into its target, so a failing command leaves a
# truncated file behind — which make would then consider up to date, silently
# shipping an empty artifact. Delete such targets so the next run rebuilds.
.DELETE_ON_ERROR:

# Files imported by the main schema — a change here must also trigger regen.
SCHEMA_IMPORTS := $(SCHEMA_DIR)/chemical_enums.yaml

.PHONY: schema
schema: $(META_OUTPUT) $(SQLA_OUTPUT) $(PYDANTIC_CRUD_OUTPUT) $(TS_OUTPUT) $(JSON_SCHEMA_OUTPUT)

# What the server reads of the schema, so it needs no LinkML at runtime.
$(META_OUTPUT): $(LINKML_SCHEMA) $(SCHEMA_IMPORTS)
	mkdir -p $(@D)
	echo "# GENERATED FILE. DO NOT EDIT." > $@
	uv run python -m zapp_atlas.schema.meta_gen $< >> $@
	uv run ruff format --quiet $@

# The API layout it uses reads the schema from $(META_OUTPUT).
$(PYDANTIC_CRUD_OUTPUT): $(LINKML_SCHEMA) $(SCHEMA_IMPORTS) $(META_OUTPUT)
	mkdir -p $(@D)
	echo "# GENERATED FILE. DO NOT EDIT." > $@
	uv run python -m zapp_atlas.schema.crud_pydanticgen $< >> $@

$(SQLA_OUTPUT): $(LINKML_SCHEMA) $(SCHEMA_IMPORTS)
	mkdir -p $(@D)
	echo "# GENERATED FILE. DO NOT EDIT." > $@
	uv run gen-sqla --declarative --sqla-style 2 $< >> $@

# The post-processor gives identifier aliases their real type -- see
# zapp_atlas/schema/typescript_post.py.
$(TS_OUTPUT): $(LINKML_SCHEMA) $(SCHEMA_IMPORTS)
	mkdir -p $(@D)
	echo "/*" > $@
	echo "GENERATED FILE. DO NOT EDIT." >> $@
	echo "*/" >> $@
	echo "" >> $@
	uv run gen-typescript $< | uv run python -m zapp_atlas.schema.typescript_post $< >> $@

# JSON Schema for the client: runtime validation (Ajv) + type-safe unmarshalling.
# The post-processor injects the "do not edit" notice and makes LinkML's
# unconditional class rules effective -- see zapp_atlas/schema/json_schema_post.py.
# Python rather than jq so the codegen needs nothing outside the uv environment.
$(JSON_SCHEMA_OUTPUT): $(LINKML_SCHEMA) $(SCHEMA_IMPORTS)
	mkdir -p $(@D)
	uv run gen-json-schema $< | uv run python -m zapp_atlas.schema.json_schema_post $< > $@
