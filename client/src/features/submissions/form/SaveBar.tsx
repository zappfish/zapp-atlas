import { useFormState, useWatch } from "react-hook-form";
import { refusal } from "@/problems";
import { sameBody } from "@/schema/bodies";
import type { Values } from "./draft";
import FormActions from "./FormActions";

/** What the experiment's Save button says, and what came of the last save. */
const SaveBar = ({
  baseline,
  problem,
  isPending,
  onReload,
}: {
  /** The values as last saved; null for an experiment that never was. */
  baseline: Values | null;
  /** Why the server did not take the last save. */
  problem?: string;
  isPending: boolean;
  /** Given when the way on is to read the experiment again. */
  onReload?: () => void;
}) => {
  const state = useFormState<Values>();
  const entered = useWatch<Values>();
  const isSaved = baseline !== null && sameBody("Experiment", entered, baseline);

  return (
    <FormActions
      title={baseline ? "Experiment" : "New experiment"}
      hint={
        refusal(state) ??
        problem ??
        (!baseline ? "Not saved yet." : isSaved ? "Saved." : "Changes not saved.")
      }
      label="Save experiment"
      isPending={isPending}
      action={
        onReload && (
          <button className="btn btn--secondary" type="button" onClick={onReload}>
            Reload
          </button>
        )
      }
    />
  );
};

export default SaveBar;
