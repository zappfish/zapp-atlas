# Schema toolkit: building the editing forms against the LinkML model

How the editing client (`/edit`) gets what a form needs from the project's LinkML
schema: static types, request bodies, a check before a request is sent, and a place to
show what the server refused.

It is written for whoever builds a form, a person or an assisting LLM. Read it before
writing an editing component. Which page saves what is in ARCHITECTURE.md, "The editing
pages".

---

## The pieces

Under `client/src/schema/`, imported through the `@/` alias (`@/schema/*`):

| File | What it is | Edit by hand? |
|---|---|---|
| `index.ts` | Generated TypeScript interfaces and enums for every class | no, generated |
| `schema.json` | Generated JSON Schema of the same model, compiled with Ajv | no, generated |
| `bodies.ts` | Request bodies: `Body<Class>`, `validateBody`, `toBody`, `sameBody` | yes |
| `document.ts` | `schemaDocument`: `schema.json`, typed once | yes |
| `variants.ts` | `toInputSchema`: the schema without the `id` a body does not have | yes |
| `validation.ts` | `compile`: an Ajv validator for one class | yes |

Beside it, and used by every form:

| File | What it is |
|---|---|
| `@/problems` | `bodyResolver`, `showProblems`, `refusal`: a form's problems, whichever side found them |
| `@/api/hooks` | The calls for each level, as query and mutation hooks |
| `@/api/types` | What the API returns, typed from the server's OpenAPI document |

`index.ts` and `schema.json` are generated from the LinkML schema and carry a
do-not-edit notice. See [Regenerating](#regenerating).

---

## Mental model

The LinkML schema (`server/src/zapp_atlas/schema/…schema.yaml`) is the single source of
truth. Two client files are generated from it:

- `index.ts`, the TypeScript types: shapes, enums, and each slot's description.
- `schema.json`, a JSON Schema: the constraints, checked at runtime.

The rest is generic code over those two. Nothing is written per class.

| A form needs | It comes from |
|---|---|
| Types for its values | `Body<Class>`, from the server's OpenAPI document |
| The body to send | `toBody`, which makes it from the form's values |
| A check before sending | `bodyResolver`, which holds the body to `schema.json` |
| The server's refusal, on its fields | `showProblems` |

The server decides what is accepted. The client's check is there to say so sooner.

---

## 1. Types

Enums and the classes as they are read come from `@/schema`:

```ts
import type { Study, StressorChemical } from "@/schema";
import { ManufacturerEnum, SeverityEnum } from "@/schema";
```

Each slot's description in the LinkML schema is kept as JSDoc, so an editor shows it on
hover. It is good source text for a field's help.

A request body is a different shape from a record that is read. It has no `id`, none of
the slots the server sets, and not the level beneath it, which is saved through its own
routes:

```ts
import type { Body } from "@/schema/bodies";

type Values = Body<"ExposureEvent">; // what POST and PUT accept
```

`Body<Class>` is the server's `<Class>Input` model, so the compiler refuses a field the
API would.

## 2. Request bodies

`toBody` turns a form's values, or a record as it was read, into the body that says the
same thing. It leaves out what the schema marks `readOnly` (ids, and the slots the server
sets) and anything blank, at every depth, including a row or a list with nothing in it.
It throws on a key the schema does not have.

`toBody` writes a body in the schema's order, so `sameBody` can tell whether a form says
anything its saved record does not. That is what "Saved." and "Changes not saved." are
decided by. react-hook-form's own dirty flag is not used for it, since it stays set after
the saved values come back.

`validateBody(name)` is the Ajv validator for a class's body: every constraint the schema
puts on the class. A form does not call it directly; `bodyResolver` does.

```ts
import { toBody, validateBody } from "@/schema/bodies";

const body = toBody("Experiment", values);
const validate = validateBody("Experiment");
validate(body); // validate.errors: every problem, each with an instancePath
```

`tests/request-examples.test.ts` holds `validateBody` to passing every example body the
server accepts (`npm test`).

## 3. A form

The forms use [react-hook-form](https://react-hook-form.com), one form per level of the
study tree. A form's values are the request body: fields are registered under the
schema's slot names (`stressor.0.chemical_id`), so nothing translates between the two.

```tsx
type Values = Body<"ExposureEvent">;

/** What a new one starts with. Only what is chosen for the user is here. */
const BLANK: Values = {
  route: "aquatic_environment",
  regimen: { exposure_regimen_type: "continuous" },
};

/** The record's own fields as a body, without the level beneath it. */
const ownFields = (saved: ExposureEvent): Values =>
  toBody("ExposureEvent", { ...saved, phenotype_observation: undefined });

const form = useForm<Values>({
  // `values`, not `defaultValues`: the form follows the record when it is read again.
  values: saved ? ownFields(saved) : BLANK,
  resolver: bodyResolver("ExposureEvent"),
  // Checked on leaving a field, then as it is corrected.
  mode: "onTouched",
});
```

`bodyResolver(name, also)` makes the body from the values, checks it with
`validateBody`, and puts each problem on the field it is about. A body leaves out rows
with nothing in them, so the resolver counts a problem's position back into the form's
rows. `also` is for a rule the schema cannot state, such as an end stage that comes
before the start stage. It is given the values and answers with problems.

Saving sends the body, and puts a refusal's problems on the same fields:

```tsx
const save = useSaveExposure(studyId, experimentId, saved?.id ?? null);

const submit = form.handleSubmit((values) =>
  save.mutate(toBody("ExposureEvent", values), {
    onError: (error) => {
      if (error instanceof ApiError) showProblems(form.setError, error.problems);
    },
  }),
);
```

The line beside the Save button says what happened:

```tsx
const isSaved = saved && sameBody("ExposureEvent", form.watch(), ownFields(saved));

<EntryStatus role="status">
  {refusal(form.formState) ??
    save.error?.message ??
    (!saved ? "Not saved yet." : isSaved ? "Saved." : "Changes not saved.")}
</EntryStatus>
```

`refusal` answers when the form's own check stopped the last save. A problem can land on
a field the page is not showing, and a save that did nothing has to say so.

## 4. Fields

`Field` (`features/submissions/form/Field.tsx`) is a label, a control, and the control's
problem. Give it the slot's `name` and it shows whatever the resolver or the server put
there:

```tsx
const { register, watch } = useFormContext<Body<"ExposureEvent">>();
const supplier = watch("stressor.0.manufacturer");

<Field label="Chemical supplier of the test substance" name="stressor.0.manufacturer">
  {(id, _labelId, errorProps) => (
    <SelectInput id={id} {...errorProps} {...register("stressor.0.manufacturer")}>
      <option value="">Select a supplier</option>
      {Object.values(ManufacturerEnum).map((each) => (
        <option key={each} value={each}>
          {supplierLabel(each)}
        </option>
      ))}
    </SelectInput>
  )}
</Field>

{/* The schema requires the name when the list is escaped. */}
{supplier === ManufacturerEnum.other_not_listed && (
  <Field label="Supplier name" name="stressor.0.unrecognized_manufacturer_name">
    {(id, _labelId, errorProps) => (
      <TextInput
        id={id}
        {...errorProps}
        {...register("stressor.0.unrecognized_manufacturer_name", {
          shouldUnregister: true,
        })}
      />
    )}
  </Field>
)}
```

The select's options are the schema's enum. The second field is asked for only while
the first says "other", and `shouldUnregister` takes its value out of the form when it
goes, so a name is not saved beside a listed supplier.

`sections/ExperimentSection.tsx` and `ExposureEventCard.tsx` are the fullest examples.

---

## What is easy to get wrong

- **A field that leaves the page leaves the form, if it is registered with
  `shouldUnregister`.** That is right for a field shown only while another says so, as
  above. It is wrong for folding. A folded section or card is hidden (`EntryFold`, or
  the `hidden` attribute) and stays mounted. Unmounting it drops those values, and the
  next save clears them on the server.
- **A value the page stops asking for has to be cleared.** A field that is only hidden
  by a condition keeps its value. `shouldUnregister` clears one field; where a choice
  rules out several, clear them when it is made, as choosing a regimen does
  (`NOT_ASKED` in `ExperimentSection.tsx`). "Remove notes" clears the notes, not only
  the box.
- **A control that holds more than the schema stores keeps the rest to itself.** A
  stage is typed as a time and stored as a ZFS stage (`StageField`). A quantity is a
  number and a unit (`useQuantity`). They hold what was typed in component state and
  give the form the schema's value.
- **Text such a control cannot read is given to the form as typed.** The schema then
  refuses it and the save stops. Given as nothing, it would be saved as no value, over
  the one stored. `asNumber` does the same for a plain number box.
- **A problem needs somewhere to show.** A control that is not a `Field`, such as the
  panel that picks a chemical, reads its own problem with `useFormState` and shows it.
- **A term is sent by its id.** The server checks it against the reference bundle and
  supplies its label. A slot says which ontology it draws from with `id_prefixes`,
  which reaches `schema.json` as a `pattern`.
- **A card saves what its level owns.** Nothing sends two levels in one request.
  `toBody` does not know the levels: give it a record without the level beneath it (an
  experiment without its `exposure_event`), or the result is not a body.
- **`id` is server-assigned.** A body never carries one; `toBody` leaves it out with
  everything else the schema marks `readOnly`.
- **Ajv is `strict: false`, `allErrors: true`.** Not strict, because the generated
  schema carries LinkML's annotation keywords and `["string", "null"]` unions.
  `allErrors`, so one check reports every field's problem.

---

## Regenerating

After the LinkML schema changes:

```sh
cd server && make schema
```

This regenerates the server's Pydantic and SQLAlchemy code and the client's `index.ts`
and `schema.json`. After a route or a model changes, `just api-types` regenerates the
client's API types and the request examples its tests are held to.

Running the client in development is in CLAUDE.md, under "Commands".
