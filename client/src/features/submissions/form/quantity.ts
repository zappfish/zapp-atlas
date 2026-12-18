import { useState } from "react";
import { useController } from "react-hook-form";
import type { components } from "@/api/openapi";

/** The units offered, with the saved one if it is none of them. */
export const withSaved = (units: string[], saved: string) =>
  units.includes(saved) ? units : [...units, saved];

type Quantity = components["schemas"]["QuantityValue"];

const DECIMAL = /^\d+(\.\d+)?$/;

/**
 * A number and the unit it is in, as one value.
 *
 * What is typed and the unit chosen are held here, and the form is given a
 * quantity once something is typed. A unit with no number measures nothing,
 * so it is never the form's value. Text that is not a number is given as
 * typed, for the schema to refuse: given as nothing, it would be saved as no
 * quantity, over the one stored.
 */
export const useQuantity = (name: string, defaultUnit: string) => {
  const { field } = useController({ name });
  const saved = field.value as Quantity | null | undefined;
  const [text, setText] = useState(
    saved?.numeric_value == null ? "" : String(saved.numeric_value),
  );
  const [unit, setUnit] = useState(saved?.unit ?? defaultUnit);

  const hold = (nextText: string, nextUnit: string) => {
    setText(nextText);
    setUnit(nextUnit);
    field.onChange(
      nextText.trim() === ""
        ? undefined
        : { numeric_value: asNumber(nextText), unit: nextUnit },
    );
  };

  return {
    text,
    unit,
    type: (next: string) => hold(next, unit),
    choose: (next: string) => hold(text, next),
    onBlur: field.onBlur,
    // Said as it is typed; the schema's own refusal waits for the box to be left.
    error:
      text.trim() === "" || DECIMAL.test(text.trim())
        ? undefined
        : "Enter a number, e.g. 10 or 2.5.",
  };
};

/**
 * For a text box whose slot holds a number: the number that was typed, or
 * nothing for an empty box. Anything else is kept as typed, so the schema
 * can say it is not a number; a box that quietly held nothing would not be
 * saved and would not say why.
 */
export const asNumber = (typed: string | number | null | undefined) => {
  if (typeof typed !== "string") return typed;
  if (typed.trim() === "") return null;
  return DECIMAL.test(typed.trim()) ? Number(typed) : typed;
};
