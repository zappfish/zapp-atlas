/**
 * The request-body flavour of the generated JSON Schema (`./schema.json`),
 * derived at runtime so there is no second generated file.
 *
 * The generated schema describes each class as it is read back, with its
 * `id` required. Every class's constraints live in the document's `$defs`
 * (nested references are `$ref`s into `$defs`), so dropping `id` from a
 * def's `required` list reaches every place the class is used.
 */

export interface JSONSchemaDef {
  required?: string[];
  [key: string]: unknown;
}

export interface JSONSchemaDocument {
  $defs?: Record<string, JSONSchemaDef>;
  [key: string]: unknown;
}

/**
 * Return a copy of `schema` where each `$defs` entry keeps only the required
 * fields for which `keep(field)` is true. Empty `required` arrays are removed.
 */
function transformRequired(
  schema: JSONSchemaDocument,
  keep: (field: string) => boolean,
): JSONSchemaDocument {
  const defs = schema.$defs ?? {};
  const nextDefs: Record<string, JSONSchemaDef> = {};

  for (const [name, def] of Object.entries(defs)) {
    if (!Array.isArray(def.required)) {
      nextDefs[name] = def;
      continue;
    }
    const required = def.required.filter(keep);
    if (required.length > 0) {
      nextDefs[name] = { ...def, required };
    } else {
      const clone = { ...def };
      delete clone.required;
      nextDefs[name] = clone;
    }
  }

  return { ...schema, $defs: nextDefs };
}

/** Request bodies: `id` is server-generated, so drop it from `required`. */
export function toInputSchema(schema: JSONSchemaDocument): JSONSchemaDocument {
  return transformRequired(schema, (field) => field !== "id");
}
