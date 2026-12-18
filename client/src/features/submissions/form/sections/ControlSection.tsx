import { useId, useState } from "react";
import { useFormContext } from "react-hook-form";
import {
  AddButton,
  AddRow,
  FieldBox,
  FieldValueLabel,
  RadioGroup,
  RadioLabel,
} from "@/styles/elements";
import { ROLES, type ControlType, type GroupPath, type Values } from "../draft";
import Field from "../Field";

const OPTIONS = Object.entries(ROLES) as [ControlType, string][];

/** Which kind of control a group is. Changing it leaves the rest of the group alone. */
export const ControlRole = ({ at }: { at: GroupPath }) => {
  const { register } = useFormContext<Values>();
  return (
    <Field wide label="Control type" name={`${at}.control_type`} labels="value">
      {(_id, labelId) => (
        <RadioGroup role="radiogroup" aria-labelledby={labelId}>
          {OPTIONS.map(([value, label]) => (
            <RadioLabel key={value}>
              <input type="radio" value={value} {...register(`${at}.control_type`)} />
              {label}
            </RadioLabel>
          ))}
        </RadioGroup>
      )}
    </Field>
  );
};

/**
 * Asks which kind of control to add. The answer adds it; until then there is
 * nothing to save. Asked at once while the experiment has no control.
 */
export const AddControl = ({
  hasControls,
  onAdd,
}: {
  hasControls: boolean;
  onAdd: (role: ControlType) => void;
}) => {
  const [isAsking, setIsAsking] = useState(false);
  const labelId = useId();

  if (hasControls && !isAsking) {
    return (
      <AddRow>
        <AddButton type="button" onClick={() => setIsAsking(true)}>
          + Add another control
        </AddButton>
      </AddRow>
    );
  }

  return (
    <FieldBox>
      <FieldValueLabel id={labelId}>
        {hasControls ? "Which kind of control?" : "Control type"}
      </FieldValueLabel>
      <RadioGroup role="radiogroup" aria-labelledby={labelId}>
        {OPTIONS.map(([role, label]) => (
          <RadioLabel key={role}>
            <input
              type="radio"
              checked={false}
              onChange={() => {
                onAdd(role);
                setIsAsking(false);
              }}
            />
            {label}
          </RadioLabel>
        ))}
      </RadioGroup>
    </FieldBox>
  );
};
