import { useFormContext, useWatch } from "react-hook-form";
import {
  FieldGrid,
  RadioGroup,
  RadioItem,
  RadioLabel,
  TextArea,
} from "@/styles/elements";
import type { GroupPath, Values } from "../draft";
import { REARING_INFO } from "../explanations";
import Field from "../Field";
import InfoTip from "../InfoTip";

const REARING = [
  { value: true, label: "Standard" },
  { value: false, label: "Non-standard" },
];

/** How a treatment group's fish were kept. */
const Rearing = ({ at }: { at: GroupPath }) => {
  const { register, setValue } = useFormContext<Values>();
  const isStandard = useWatch<Values, `${GroupPath}.standard_rearing_condition`>({
    name: `${at}.standard_rearing_condition`,
  });

  return (
    <FieldGrid>
      {/* A group of radios has no one control to point `for` at, so the
          label is a span and the group is named by it. */}
      <Field wide label="Fish rearing conditions" labels="value">
        {(_id, labelId) => (
          <RadioGroup role="radiogroup" aria-labelledby={labelId}>
            {REARING.map((option) => (
              <RadioItem key={option.label}>
                <RadioLabel>
                  {/* A radio's own value is text; the slot is a yes or no. */}
                  <input
                    type="radio"
                    checked={isStandard === option.value}
                    onChange={() => {
                      setValue(`${at}.standard_rearing_condition`, option.value, {
                        shouldDirty: true,
                      });
                      // Asked for only when the rearing was not standard.
                      if (option.value) {
                        setValue(`${at}.rearing_condition_comment`, null);
                      }
                    }}
                  />
                  {option.label}
                </RadioLabel>
                {REARING_INFO[option.label] && (
                  <InfoTip label={`${option.label} rearing`}>
                    <p>{REARING_INFO[option.label]}</p>
                  </InfoTip>
                )}
              </RadioItem>
            ))}
          </RadioGroup>
        )}
      </Field>

      {isStandard === false && (
        <Field
          wide
          label="Describe the conditions"
          name={`${at}.rearing_condition_comment`}
        >
          {(id, _labelId, errorProps) => (
            <TextArea
              id={id}
              rows={3}
              {...errorProps}
              {...register(`${at}.rearing_condition_comment`)}
            />
          )}
        </Field>
      )}
    </FieldGrid>
  );
};

export default Rearing;
