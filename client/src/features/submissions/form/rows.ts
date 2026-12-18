import { useCallback, useRef, useState } from "react";
import { useFieldArray, useFormContext } from "react-hook-form";

/**
 * The rows of a list in the form, each with a key that is its own for as long
 * as it is on the page.
 *
 * `useFieldArray` gives its rows new keys when the list it names moves, as a
 * group's exposures do when a group above it is removed. Their cards would be
 * made anew, and lose what is folded and any image chosen but not uploaded.
 *
 * Keep to one of these for a list: another would not hear of a row added here.
 */
export const useRows = <Row extends object>(name: string) => {
  const { control } = useFormContext();
  const { fields, append, remove } = useFieldArray({ control, name });
  const [keys, setKeys] = useState(() => fields.map((_, i) => i));
  const next = useRef(keys.length);

  return {
    keys,
    append: useCallback(
      (row: Row) => {
        const key = next.current++;
        setKeys((was) => [...was, key]);
        append(row);
      },
      [append],
    ),
    remove: useCallback(
      (index: number) => {
        setKeys((was) => was.filter((_, i) => i !== index));
        remove(index);
      },
      [remove],
    ),
  };
};
