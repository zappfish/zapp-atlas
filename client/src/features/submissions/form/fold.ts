import { useCallback, useState } from "react";
import { get, useFormState, type FieldErrors } from "react-hook-form";

/** The first message at a place in the form's problems, or anywhere beneath it. */
export const messageUnder = (errors: FieldErrors, path?: string): string | undefined => {
  const find = (at: unknown): string | undefined => {
    if (typeof at !== "object" || at === null) return undefined;
    if ("message" in at && typeof at.message === "string") return at.message;
    for (const [key, each] of Object.entries(at)) {
      // `ref` is the control itself, which is not a place to look.
      const found = key === "ref" ? undefined : find(each);
      if (found !== undefined) return found;
    }
    return undefined;
  };
  return find(path === undefined ? errors : get(errors, path));
};

/**
 * Whether a section or card is open. One with a problem in it opens, so the
 * problem is not folded away, and is left open once the problem is fixed.
 */
export const useFold = (startsOpen: boolean, hasProblem: boolean) => {
  const [isOpen, setIsOpen] = useState(startsOpen);
  if (hasProblem && !isOpen) setIsOpen(true);
  const toggle = useCallback(() => setIsOpen((was) => !was), []);
  return { isOpen: isOpen || hasProblem, toggle };
};

/** The same, for a card of the form, by where its values are. */
export const useCardFold = (startsOpen: boolean, at: string) => {
  const { errors } = useFormState({ name: at });
  return useFold(startsOpen, messageUnder(errors, at) !== undefined);
};
