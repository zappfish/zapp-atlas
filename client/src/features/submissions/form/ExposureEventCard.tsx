import { memo } from "react";
import { useFormContext, useWatch } from "react-hook-form";
import {
  EntryCard,
  EntryCaret,
  EntryFold,
  EntryHead,
  GroupSummaryText,
  GroupToggle,
} from "@/styles/elements";
import CardProblems from "./CardProblems";
import { isSavedId, type ExposurePath, type Values } from "./draft";
import { useCardFold } from "./fold";
import RemoveRow from "./RemoveRow";
import { ExposureFields } from "./sections/ExposureSection";
import { useExposureSummary } from "./summary";

/** The slots of an exposure event that the card has a field for. */
const SHOWN = [
  "stressors",
  "vehicles",
  "route",
  "regimen",
  "exposure_start_time",
  "exposure_start_stage",
  "exposure_end_time",
  "exposure_end_stage",
  "additional_exposure_condition",
];

/** One exposure event of a treatment group. Saved with the experiment. */
const ExposureEventCard = memo(
  ({
    n,
    at,
    index,
    onRemove,
  }: {
    n: number;
    at: ExposurePath;
    /** Its place in the group's list, which removing it needs. */
    index: number;
    onRemove: (index: number) => void;
  }) => {
    const { getValues } = useFormContext<Values>();
    const exposure = useWatch<Values, ExposurePath>({ name: at });
    // Opened to be filled in, and folded to a line when it was saved before.
    const { isOpen, toggle } = useCardFold(!isSavedId(getValues(`${at}.id`)), at);
    const summary = useExposureSummary(exposure ? [exposure] : []);

    return (
      <EntryCard role="group" aria-label={`Exposure event ${n}`}>
        <EntryHead>
          <GroupToggle type="button" onClick={toggle} aria-expanded={isOpen}>
            <EntryCaret aria-hidden="true" isOpen={isOpen}>
              ▶
            </EntryCaret>
            {/* Named for what it is, once that is known; its number is the
                lesser label. */}
            {summary || `Exposure event ${n}`}
          </GroupToggle>
          {summary && <GroupSummaryText>Exposure event {n}</GroupSummaryText>}
          <RemoveRow
            name={`Exposure event ${n}`}
            isSaved={isSavedId(exposure?.id)}
            onRemove={() => onRemove(index)}
          />
        </EntryHead>

        <EntryFold hidden={!isOpen}>
          <CardProblems at={at} shown={SHOWN} />
          <ExposureFields at={at} />
        </EntryFold>
      </EntryCard>
    );
  },
);
ExposureEventCard.displayName = "ExposureEventCard";

export default ExposureEventCard;
