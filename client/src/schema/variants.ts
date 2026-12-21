/**
 * The request-body flavour of the generated JSON Schema (`./schema.json`),
 * derived at runtime so there is no second generated file.
 *
 * The generated schema describes each class as it is read back. A body has
 * two differences, and both are made in the document's `$defs`, which every
 * use of a class refers to:
 *
 * - No `id` is required: the server assigns them.
 * - A list of rows that keep their ids between saves (`KEPT_ROWS`) is always
 *   given, if only as `[]`. It says which rows stay, so the server does not
 *   guess what a missing one means.
 */

/**
 * The rows of an experiment that keep their ids from one save to the next:
 * images hang from observations, and observations name groups as controls.
 * The server's `RECONCILED` (`api/layout.py`). Everything else an experiment
 * owns is stored again on each save, and has no id.
 */
export const KEPT_ROWS: ReadonlySet<string> = new Set([
  "TreatmentGroup",
  "ExposureEvent",
  "Observation",
]);

/** A property of a class, as JSON Schema writes it. */
export interface Property {
  readOnly?: boolean;
  type?: string | string[];
  $ref?: string;
  anyOf?: Property[];
  items?: Property;
}

export interface JSONSchemaDef {
  required?: string[];
  properties?: Record<string, Property>;
  [key: string]: unknown;
}

export interface JSONSchemaDocument {
  $defs?: Record<string, JSONSchemaDef>;
  [key: string]: unknown;
}

/** Does a property list rows that keep their ids? */
const listsKeptRows = (property: Property) =>
  KEPT_ROWS.has(property.items?.$ref?.replace("#/$defs/", "") ?? "");

/** One class as a body gives it. */
function asInput(def: JSONSchemaDef): JSONSchemaDef {
  const properties = { ...def.properties };
  const required = (def.required ?? []).filter((field) => field !== "id");
  for (const [name, property] of Object.entries(properties)) {
    if (!listsKeptRows(property)) continue;
    properties[name] = { ...property, type: "array" };
    required.push(name);
  }

  const input: JSONSchemaDef = { ...def };
  if (def.properties) input.properties = properties;
  // An empty `required` says nothing, and some drafts refuse it.
  delete input.required;
  if (required.length > 0) input.required = required;
  return input;
}

/** The document with every class as a request body gives it. */
export function toInputSchema(schema: JSONSchemaDocument): JSONSchemaDocument {
  return {
    ...schema,
    $defs: Object.fromEntries(
      Object.entries(schema.$defs ?? {}).map(([name, def]) => [name, asInput(def)]),
    ),
  };
}
