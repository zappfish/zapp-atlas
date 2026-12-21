import { useState } from "react";
import { useFormContext, useFormState, useWatch } from "react-hook-form";
import { AddButton, AddRow, EmptyText } from "@/styles/elements";
import { groupNames, isSavedId, newControl, newGroup, type Group, type Values } from "./draft";
import { useEditor } from "./editor";
import { messageUnder } from "./fold";
import FormSection from "./FormSection";
import { useRows } from "./rows";
import { AddControl } from "./sections/ControlSection";
import { SECTIONS, type SectionSlug } from "./sections";
import TreatmentGroupCard from "./TreatmentGroupCard";

const [, TREATED, CONTROLS] = SECTIONS;

/**
 * The experiment's groups, in two sections: those that were treated, and the
 * controls. They are one list, so each card is told its place in that list.
 */
const GroupSections = ({ active }: { active: SectionSlug }) => {
  const { getValues } = useFormContext<Values>();
  const { newKey } = useEditor();
  const { keys, append, remove } = useRows<Group>("treatment_groups");
  // Renders this again when a role changes. The roles are then read from the
  // form itself, which has a row that was added before this hears of it.
  useWatch<Values, "treatment_groups", Values, string[]>({
    name: "treatment_groups",
    compute: (groups) => groups.map((group) => group.control_type ?? ""),
  });
  const { errors } = useFormState({ name: "treatment_groups" });

  const groups = getValues("treatment_groups");
  const names = groupNames(groups);
  // A saved experiment opens on the first group of each section, and one
  // added on this visit is there to be filled in.
  const [opening] = useState(
    () => new Set([names.indexOf("Treatment group 1"), names.indexOf("Control 1")]),
  );
  const startsOpen = (i: number) => opening.has(i) || !isSavedId(groups[i]?.id);

  const cards = (isControl: boolean) =>
    keys.flatMap((key, i) =>
      Boolean(groups[i]?.control_type) === isControl
        ? [
            <TreatmentGroupCard
              key={key}
              name={names[i]!}
              index={i}
              startsOpen={startsOpen(i)}
              isControl={isControl}
              onRemove={remove}
            />,
          ]
        : [],
    );
  const hasProblem = (isControl: boolean) =>
    groups.some(
      (group, i) =>
        Boolean(group.control_type) === isControl &&
        messageUnder(errors, `treatment_groups.${i}`) !== undefined,
    );
  const treated = cards(false);
  const controls = cards(true);

  return (
    <>
      <FormSection
        slug={TREATED.slug}
        title={TREATED.label}
        step={2}
        isActive={active === TREATED.slug}
        hasProblem={hasProblem(false)}
      >
        <EmptyText>
          Use a group for each different set of fish, such as another dose or
          another fish line. A second exposure of the same fish is another
          exposure event in their group.
        </EmptyText>
        {treated}
        <AddRow>
          <AddButton type="button" onClick={() => append(newGroup(newKey()))}>
            + Add a treatment group
          </AddButton>
        </AddRow>
      </FormSection>

      <FormSection
        slug={CONTROLS.slug}
        title={CONTROLS.label}
        step={3}
        isActive={active === CONTROLS.slug}
        hasProblem={hasProblem(true)}
      >
        {controls}
        <AddControl
          hasControls={controls.length > 0}
          onAdd={(role) => append(newControl(newKey(), role))}
        />
      </FormSection>
    </>
  );
};

export default GroupSections;
