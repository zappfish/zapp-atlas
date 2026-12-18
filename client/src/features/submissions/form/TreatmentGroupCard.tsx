import { memo } from "react";
import { useFormContext, useWatch } from "react-hook-form";
import { describeFish } from "@/fish";
import {
  EmptyText,
  EntryCard,
  EntryCaret,
  EntryFold,
  EntryHead,
  EntryList,
  EntryListAdd,
  EntryListHead,
  EntryNested,
  EntryTitle,
  FieldGrid,
  GroupSummaryText,
  GroupToggle,
} from "@/styles/elements";
import CardProblems from "./CardProblems";
import {
  comparedWith,
  isSavedId,
  newExposure,
  newObservation,
  type Exposure,
  type GroupPath,
  type Observation,
  type Values,
} from "./draft";
import { useSavedImages } from "./editor";
import ExposureEventCard from "./ExposureEventCard";
import { useCardFold } from "./fold";
import ObservationCard from "./ObservationCard";
import RemoveRow from "./RemoveRow";
import { useRows } from "./rows";
import { ControlRole } from "./sections/ControlSection";
import FishSection from "./sections/FishSection";
import Rearing from "./sections/Rearing";
import { useExposureSummary } from "./summary";

/** The slots of a group that the card has a field for. A fish's own are not. */
const SHOWN = [
  "control_type",
  "standard_rearing_condition",
  "rearing_condition_comment",
  "exposures",
  "observations",
];

/** Which group it is, by its fish and what they were exposed to. */
const Summary = ({ at }: { at: GroupPath }) => {
  const fish = useWatch<Values, `${GroupPath}.fish`>({ name: `${at}.fish` });
  const exposures = useWatch<Values, `${GroupPath}.exposures`>({
    name: `${at}.exposures`,
  });
  const exposed = useExposureSummary(exposures ?? []);
  const text = [fish && describeFish(fish), exposed].filter(Boolean).join(" • ");
  return text ? <GroupSummaryText>{text}</GroupSummaryText> : null;
};

const Exposures = ({ at }: { at: GroupPath }) => {
  const { keys, append, remove } = useRows<Exposure>(`${at}.exposures`);
  return (
    <EntryNested>
      <EntryListHead>
        <EntryTitle>Exposure events</EntryTitle>
        <EntryListAdd type="button" onClick={() => append(newExposure())}>
          + Add an exposure event
        </EntryListAdd>
      </EntryListHead>
      {keys.length === 0 && <EmptyText>Not exposed to anything.</EmptyText>}
      {keys.map((key, i) => (
        <ExposureEventCard
          key={key}
          n={i + 1}
          at={`${at}.exposures.${i}`}
          index={i}
          onRemove={remove}
        />
      ))}
    </EntryNested>
  );
};

const Observations = ({ at }: { at: GroupPath }) => {
  const { keys, append, remove } = useRows<Observation>(`${at}.observations`);
  const groupId = useWatch<Values, `${GroupPath}.id`>({ name: `${at}.id` });
  return (
    <EntryNested>
      <EntryListHead>
        <EntryTitle>Observations</EntryTitle>
        <EntryListAdd type="button" onClick={() => append(newObservation())}>
          + Add an observation
        </EntryListAdd>
      </EntryListHead>
      {keys.length === 0 && <EmptyText>No observations of this group yet.</EmptyText>}
      {keys.map((key, i) => (
        <ObservationCard
          key={key}
          n={i + 1}
          at={`${at}.observations.${i}`}
          index={i}
          groupId={groupId}
          onRemove={remove}
        />
      ))}
    </EntryNested>
  );
};

/**
 * One group of fish that were treated alike: which fish, how they were kept,
 * what they were exposed to and what was seen in them. A control is the same
 * with a role. Saved with the experiment.
 */
const TreatmentGroupCard = memo(
  ({
    name,
    index,
    startsOpen,
    isControl,
    onRemove,
  }: {
    /** "Treatment group 2", or "Control 1". */
    name: string;
    /** Its place among all the experiment's groups, controls included. */
    index: number;
    startsOpen: boolean;
    isControl: boolean;
    onRemove: (index: number) => void;
  }) => {
    const at: GroupPath = `treatment_groups.${index}`;
    const { getValues } = useFormContext<Values>();
    const id = useWatch<Values, `${GroupPath}.id`>({ name: `${at}.id` });
    const { isOpen, toggle } = useCardFold(startsOpen, at);
    const imagesOf = useSavedImages();

    const reasonNot = () => {
      const groups = getValues("treatment_groups");
      const compared = id == null ? [] : comparedWith(groups, id);
      if (compared.length > 0) {
        return `It is what ${compared.join(", ")} ${compared.length === 1 ? "is" : "are"} compared with. Clear that first.`;
      }
      const images = (groups[index]?.observations ?? []).flatMap((each) => imagesOf(each.id));
      return images.length > 0
        ? "There are images of its observations. Remove the images first."
        : null;
    };

    return (
      <EntryCard role="group" aria-label={name}>
        <EntryHead>
          <GroupToggle type="button" onClick={toggle} aria-expanded={isOpen}>
            <EntryCaret aria-hidden="true" isOpen={isOpen}>
              ▶
            </EntryCaret>
            {name}
          </GroupToggle>
          <Summary at={at} />
          <RemoveRow
            name={name}
            contents="its exposure events and observations"
            isSaved={isSavedId(id)}
            reasonNot={reasonNot}
            onRemove={() => onRemove(index)}
          />
        </EntryHead>

        <EntryFold hidden={!isOpen}>
          <CardProblems at={at} shown={SHOWN} />
          <EntryList>
            {isControl && (
              <FieldGrid>
                <ControlRole at={at} />
              </FieldGrid>
            )}
            <FishSection at={at} />
            <Rearing at={at} />
          </EntryList>
          <Exposures at={at} />
          <Observations at={at} />
        </EntryFold>
      </EntryCard>
    );
  },
);
TreatmentGroupCard.displayName = "TreatmentGroupCard";

export default TreatmentGroupCard;
