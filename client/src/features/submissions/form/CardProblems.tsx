import { get, useFormState } from "react-hook-form";
import { FieldError } from "@/styles/elements";
import { messageUnder } from "./fold";

/**
 * Problems with a card that none of its fields show: with the row as a whole,
 * or with a slot the page has no field for.
 */
const CardProblems = ({ at, shown }: { at: string; shown: readonly string[] }) => {
  const { errors } = useFormState({ name: at });
  const here = get(errors, at) as Record<string, unknown> | undefined;
  if (!here) return null;

  const messages =
    typeof here.message === "string"
      ? [here.message]
      : Object.keys(here)
          .filter((slot) => !shown.includes(slot))
          .flatMap((slot) => messageUnder(errors, `${at}.${slot}`) ?? []);
  return messages.map((message) => <FieldError key={message}>{message}</FieldError>);
};

export default CardProblems;
