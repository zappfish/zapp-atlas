# Schema toolkit: building the editing forms against the LinkML model

How the editing client gets what a form needs from the project's LinkML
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
| `variants.ts` | `toInputSchema`: the schema of a body, where a new row has no `id` yet | yes |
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

The LinkML schema (`schema/…schema.yaml`) is the single source of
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

A request body is a different shape from a record that is read. It has none of the slots
the server sets, and not what is saved through routes of its own: a study's body has no
experiments, and an observation's has no images.

```ts
import type { Body } from "@/schema/bodies";

type Values = Body<"Experiment">; // what POST and PUT accept
```

`Body<Class>` is the server's `<Class>Input` model, so the compiler refuses a field the
API would.

## 2. Request bodies

`toBody` turns a form's values, or a record as it was read, into the body that says the
same thing. It leaves out what the schema marks `readOnly` (the slots the server sets) and
anything blank, at every depth, including a row or a list with nothing in it. It throws on
a key the schema does not have.

Treatment groups, exposure events and observations are different, because a row left out
of a save is deleted. Their ids are kept, and so is a blank one, and an empty list of them.
`KEPT_ROWS` in `variants.ts` names the three.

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

The forms use [react-hook-form](https://react-hook-form.com), one form for each request.
A form's values are the request body: fields are registered under the schema's slot names
(`treatment_groups.0.exposures.0.stressors.0.chemical_id`), so nothing translates between
the two.

```tsx
type Values = Body<"Experiment">;

const form = useForm<Values>({
  // Once, and not `values`: a later read does not go over what is being entered.
  defaultValues: saved ? valuesOf(saved) : newExperiment(),
  resolver: bodyResolver("Experiment"),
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
const save = useSaveExperiment(studyId);

const submit = form.handleSubmit((values) =>
  save.mutate(
    // The version the form was opened from, or last saved as. Null for a new one.
    { body: toBody("Experiment", values), replaces: stored && { id, version } },
    {
      onSuccess: keep, // writes the ids of new rows into the form
      onError: (error) => {
        if (!(error instanceof ApiError)) return;
        showProblems(form.setError, error.problems, { name: "Experiment", values });
      },
    },
  ),
);
```

The line beside the Save button says what happened:

```tsx
const entered = useWatch<Values>();
const isSaved = baseline !== null && sameBody("Experiment", entered, baseline);
const hint =
  refusal(useFormState<Values>()) ??
  problem ??
  (!baseline ? "Not saved yet." : isSaved ? "Saved." : "Changes not saved.");
```

This is a component of its own (`SaveBar.tsx`), so that only it renders again at each
keystroke.

`refusal` answers when the form's own check stopped the last save. A problem can land on
a field the page is not showing, and a save that did nothing has to say so.

## 4. Fields

`Field` (`features/submissions/form/Field.tsx`) is a label, a control, and the control's
problem. Give it the slot's `name` and it shows whatever the resolver or the server put
there:

```tsx
// `at` is the substance's place in the form: `treatment_groups.0.exposures.0.stressors.0`.
const { register } = useFormContext<Values>();
const supplier = useWatch<Values>({ name: `${at}.manufacturer` });

<Field label="Chemical supplier of the test substance" name={`${at}.manufacturer`}>
  {(id, _labelId, errorProps) => (
    <SelectInput id={id} {...errorProps} {...register(`${at}.manufacturer`)}>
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
  <Field label="Supplier name" name={`${at}.unrecognized_manufacturer_name`}>
    {(id, _labelId, errorProps) => (
      <TextInput
        id={id}
        {...errorProps}
        {...register(`${at}.unrecognized_manufacturer_name`)}
      />
    )}
  </Field>
)}
```

The select's options are the schema's enum. The second field is asked for only while
the first says "other", and choosing a listed supplier clears it (left out above), so a
name is not saved beside one.

`sections/ExposureSection.tsx` and `TreatmentGroupCard.tsx` are the fullest examples.

---

## What is easy to get wrong

- **A value the page stops asking for has to be cleared.** A field keeps its value when it
  leaves the page, so clear it when the choice that rules it out is made, as choosing a
  regimen does (`NOT_ASKED` in `ExposureSection.tsx`). "Remove notes" clears the notes,
  not only the box. Do not use `shouldUnregister`: it drops a value whenever its field
  unmounts, for whatever reason, and the next save clears it on the server.
- **A folded section or card stays mounted.** It is hidden (`EntryFold`, or the `hidden`
  attribute). Unmounting it loses what its controls and image cards hold.
- **A field with no value takes the default at its path.** React Hook Form does this, and
  a path names a place in a list, so a row added where one was removed would take the
  removed row's values. `ExperimentEditor.tsx` empties the defaults once the form is made.
- **`form.watch()` and `watch(name)` render the whole page at every keystroke.** Use
  `useWatch({ name })`, which renders only the component that calls it.
- **`reset` remounts every card**, even with the same values. Write what a save returned
  in place with `setValue` (`givenBySave` in `draft.ts`).
- **A control that holds more than the schema stores keeps the rest to itself.** A
  quantity is a number and a unit (`useQuantity`), and an age also fills in the ZFS stage
  it falls in (`AgeField`). They hold what was typed in component state and
  give the form the schema's value.
- **Text such a control cannot read is given to the form as typed.** The schema then
  refuses it and the save stops. Given as nothing, it would be saved as no value, over
  the one stored. `asNumber` does the same for a plain number box.
- **A problem needs somewhere to show.** A control that is not a `Field`, such as the
  panel that picks a chemical, reads its own problem with `useFormState` and shows it.
- **A term is sent by its id.** The server checks it against the reference bundle and
  supplies its label. A slot says which ontology it draws from with `id_prefixes`,
  which reaches `schema.json` as a `pattern`.
- **A row left out of a save is deleted.** An experiment is saved whole, and the server
  matches its treatment groups, exposure events and observations by `id`. `toBody` keeps
  those ids. Every other `id` is the server's, and is left out.
- **Ajv is `strict: false`, `allErrors: true`.** Not strict, because the generated
  schema carries LinkML's annotation keywords and `["string", "null"]` unions.
  `allErrors`, so one check reports every field's problem.

---

## Regenerating

After the LinkML schema changes:

```sh
just schema
```

This regenerates the server's Pydantic and SQLAlchemy code and the client's `index.ts`
and `schema.json`. After a route or a model changes, `just api-types` regenerates the
client's API types and the request examples its tests are held to.

Running the client in development is in CLAUDE.md, under "Commands".
