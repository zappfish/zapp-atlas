/**
 * Validators compiled from the generated JSON Schema (`./schema.json`) with
 * Ajv. The ones a form uses, for request bodies, are in `./bodies`.
 */

import Ajv2019 from "ajv/dist/2019";
import type { ValidateFunction } from "ajv";

import type { JSONSchemaDocument } from "./variants";

// strict:false — the LinkML output carries annotation keywords ($comment, title,
// version, metamodel_version) and multi-type ("array"|"null") slots that Ajv's
// strict mode would reject. allErrors:true so one validate() call reports every
// field problem. verbose:true so an error carries the schema it failed, whose
// `examples` say what a pattern is asking for.
const ajv = new Ajv2019({ allErrors: true, strict: false, verbose: true });

/**
 * Compile a validator for a single entity within the bundled schema document.
 * The generic `T` pairs a `$defs` entry with its generated TypeScript type;
 * both come from the same LinkML source, so the pairing can't drift.
 */
export function compile<T>(
  doc: JSONSchemaDocument,
  defName: string,
): ValidateFunction<T> {
  return ajv.compile<T>({ $defs: doc.$defs, $ref: `#/$defs/${defName}` });
}
