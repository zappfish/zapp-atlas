import { useState } from "react";
import { get, useController, useFormState } from "react-hook-form";
import { useStages } from "@/api/hooks";
import type { Stage } from "@/api/types";
import { MeasureRow, ShortSelect, TextInput } from "@/styles/elements";
import type { Age } from "./draft";
import Field from "./Field";
import { messageUnder } from "./fold";
import { asNumber } from "./quantity";
import { AGE_UNITS, stageAt, stageSpan } from "./stages";

/** ZFIN names a stage "Period:Stage", or by its period alone. */
const describe = (stage: Stage) =>
  `ZFS stage: ${stage.name.replace(":", ": ")} (${stage.stage_id})`;

/**
 * The age of the fish, as a number and its unit, and the ZFS stage it falls
 * in. Both are stored. Typing an age fills in the stage; a stage saved with no
 * age is shown as its name and the hours it covers, and no age is made up for
 * it. Clearing the age clears both.
 *
 * Text that is not a number is given to the form as typed, for the schema to
 * refuse: given as nothing, it would be saved as no age, over the one stored.
 */
const AgeField = ({
  label,
  time,
  stage,
  reminder,
}: {
  label: string;
  /** The slot the age is stored in. */
  time: string;
  /** The slot the stage is stored in. */
  stage: string;
  /** Said while neither is given. */
  reminder?: string;
}) => {
  const stages = useStages();
  const { field: age } = useController({ name: time });
  const { field: named } = useController({ name: stage });
  const { errors } = useFormState({ name: [time, stage] });
  const saved = age.value as Age | null | undefined;
  const [text, setText] = useState(
    saved?.numeric_value == null ? "" : String(saved.numeric_value),
  );
  const [unit, setUnit] = useState<Age["unit"]>(saved?.unit ?? "hour");

  const hold = (nextText: string, nextUnit: Age["unit"]) => {
    // Choosing a unit before the number is no reason to drop a saved stage.
    if (nextText !== text || nextText.trim() !== "") {
      const value = asNumber(nextText);
      age.onChange(value == null ? undefined : { numeric_value: value, unit: nextUnit });
      named.onChange(
        typeof value === "number"
          ? stageAt(stages, { numeric_value: value, unit: nextUnit })?.stage_id
          : undefined,
      );
    }
    setText(nextText);
    setUnit(nextUnit);
  };

  const typed = text.trim() !== "";
  const found = stages.find((each) => each.stage_id === named.value);

  return (
    <Field
      label={label}
      error={
        typeof get(errors, `${time}.numeric_value`)?.message === "string" ||
        (typed && typeof asNumber(text) !== "number")
          ? "Enter a number, e.g. 72."
          : (messageUnder(errors, time) ?? messageUnder(errors, stage))
      }
      hint={
        found
          ? typed
            ? describe(found)
            : `${describe(found)}, ${stageSpan(found)}`
          : typed
            ? undefined
            : reminder
      }
    >
      {(id, _labelId, errorProps) => (
        <MeasureRow>
          <TextInput
            id={id}
            inputMode="decimal"
            placeholder="e.g. 72"
            value={text}
            onChange={(event) => hold(event.target.value, unit)}
            onBlur={age.onBlur}
            {...errorProps}
          />
          <ShortSelect
            aria-label={`${label} unit`}
            value={unit}
            onChange={(event) => hold(text, event.target.value as Age["unit"])}
          >
            {AGE_UNITS.map(({ unit: each, label: name }) => (
              <option key={each} value={each}>
                {name}
              </option>
            ))}
          </ShortSelect>
        </MeasureRow>
      )}
    </Field>
  );
};

export default AgeField;
