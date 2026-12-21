import { memo, useState } from "react";
import { useController, useFormContext, useWatch } from "react-hook-form";
import { useStages } from "@/api/hooks";
import {
  EmptyText,
  EntryCard,
  EntryCaret,
  EntryFold,
  EntryHead,
  EntryList,
  EntryListAdd,
  EntryListHead,
  EntryTitle,
  FieldGrid,
  FieldHint,
  GroupSummaryText,
  GroupToggle,
  MeasureGrid,
  RadioGroup,
  RadioLabel,
} from "@/styles/elements";
import AgeField from "./AgeField";
import CardProblems from "./CardProblems";
import {
  controlOptions,
  isSavedId,
  type ControlOption,
  type ObservationPath,
  type Values,
} from "./draft";
import { useSavedImages } from "./editor";
import Field from "./Field";
import { useCardFold } from "./fold";
import ImageCard from "./ImageCard";
import RemoveRow from "./RemoveRow";
import PhenotypeFields from "./sections/PhenotypeSection";
import { ageText, stageSpan } from "./stages";

/** The slots of an observation that the card has a field for. */
const SHOWN = ["time", "stage", "phenotypes", "controls"];

const count = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`;

/**
 * The observation's images, each uploaded and described on its own. They
 * come first in the card: the phenotypes recorded are the ones they show.
 */
const Images = ({ observationId }: { observationId: number | null | undefined }) => {
  const saved = useSavedImages()(observationId);
  // Images added on this visit and not uploaded yet, by a key of their own.
  const [unsaved, setUnsaved] = useState<number[]>([]);
  const [next, setNext] = useState(0);

  const add = () => {
    setUnsaved((keys) => [...keys, next]);
    setNext(next + 1);
  };
  const leave = (key: number) =>
    setUnsaved((keys) => keys.filter((each) => each !== key));

  // An image is uploaded to a saved observation.
  if (!isSavedId(observationId)) {
    return (
      <EntryList>
        <EntryListHead>
          <EntryTitle>Images</EntryTitle>
        </EntryListHead>
        <EmptyText>Save the experiment to add images.</EmptyText>
      </EntryList>
    );
  }

  return (
    <EntryList>
      <EntryListHead>
        <EntryTitle>Images</EntryTitle>
        <EntryListAdd type="button" onClick={add}>
          + Add an image
        </EntryListAdd>
      </EntryListHead>

      {saved.length + unsaved.length === 0 && (
        <EmptyText>No images of this observation yet.</EmptyText>
      )}

      {saved.map((image, i) => (
        <ImageCard
          key={image.id}
          n={i + 1}
          observationId={observationId}
          saved={image}
        />
      ))}

      {unsaved.map((key, i) => (
        <ImageCard
          key={`new-${key}`}
          n={saved.length + i + 1}
          observationId={observationId}
          onLeave={() => leave(key)}
        />
      ))}
    </EntryList>
  );
};

/**
 * The control groups an observation is compared with, of those in this
 * experiment. Chosen, never assumed, and one need not be saved yet.
 */
const ComparedWith = ({ at, groupId }: { at: ObservationPath; groupId?: number | null }) => {
  const { field } = useController<Values, `${ObservationPath}.controls`>({
    name: `${at}.controls`,
  });
  const options = useWatch<Values, "treatment_groups", Values, ControlOption[]>({
    name: "treatment_groups",
    compute: controlOptions,
  }).filter(({ id }) => id !== groupId);
  const chosen = field.value ?? [];

  return (
    <Field wide label="Compared with" name={`${at}.controls`} labels="value">
      {(_id, labelId) =>
        options.length === 0 ? (
          <FieldHint>Add a control to the experiment to compare this with it.</FieldHint>
        ) : (
          <RadioGroup role="group" aria-labelledby={labelId}>
            {options.map(({ id, label }) => (
              <RadioLabel key={id}>
                <input
                  type="checkbox"
                  checked={chosen.includes(id)}
                  onChange={(event) =>
                    field.onChange(
                      event.target.checked
                        ? [...chosen, id]
                        : chosen.filter((each) => each !== id),
                    )
                  }
                />
                {label}
              </RadioLabel>
            ))}
          </RadioGroup>
        )
      }
    </Field>
  );
};

/**
 * What was seen of a treatment group at one time: its images, when it was,
 * and the phenotypes. All but the images are saved with the experiment.
 */
const ObservationCard = memo(
  ({
    n,
    at,
    index,
    groupId,
    onRemove,
  }: {
    n: number;
    at: ObservationPath;
    /** Its place in the group's list, which removing it needs. */
    index: number;
    /** The id or key of its own group, which it is not compared with. */
    groupId?: number | null;
    onRemove: (index: number) => void;
  }) => {
    const { getValues } = useFormContext<Values>();
    const observation = useWatch<Values, ObservationPath>({ name: at });
    const { isOpen, toggle } = useCardFold(!isSavedId(getValues(`${at}.id`)), at);
    const stages = useStages();
    const imagesOf = useSavedImages();

    const { id, time, stage: stageId } = observation ?? {};
    const isSaved = isSavedId(id);
    const images = imagesOf(id).length;
    const stage = stages.find((each) => each.stage_id === stageId);
    const phenotypes = observation?.phenotypes ?? [];
    const terms = phenotypes.flatMap(({ phenotype_term_id: term }) =>
      term ? [term.term_label ?? term.term_uri] : [],
    );
    // Named for when it was made and what was seen, once those are entered.
    const when =
      typeof time?.numeric_value === "number" ? ageText(time) : stage && stageSpan(stage);
    const title = [when, ...terms].filter(Boolean).join(" • ");
    // Its number is the lesser label, with how many images it has once saved.
    const label = [
      ...(title ? [`Observation ${n}`] : []),
      ...(isSaved ? [count(images, "image")] : []),
    ];

    return (
      <EntryCard role="group" aria-label={`Observation ${n}`}>
        <EntryHead>
          <GroupToggle type="button" onClick={toggle} aria-expanded={isOpen}>
            <EntryCaret aria-hidden="true" isOpen={isOpen}>
              ▶
            </EntryCaret>
            {title || `Observation ${n}`}
          </GroupToggle>
          {label.length > 0 && (
            <GroupSummaryText>{label.join(" • ")}</GroupSummaryText>
          )}
          <RemoveRow
            name={`Observation ${n}`}
            isSaved={isSaved}
            reasonNot={() =>
              images > 0
                ? `It has ${count(images, "image")}. Remove ${images === 1 ? "it" : "them"} first.`
                : null
            }
            onRemove={() => onRemove(index)}
          />
        </EntryHead>

        <EntryFold hidden={!isOpen}>
          <CardProblems at={at} shown={SHOWN} />
          <Images observationId={id} />

          <FieldGrid>
            <MeasureGrid>
              <AgeField
                label="Age at observation"
                time={`${at}.time`}
                stage={`${at}.stage`}
                reminder="Enter how old the fish were when this was seen."
              />
            </MeasureGrid>
            <ComparedWith at={at} groupId={groupId} />
          </FieldGrid>

          <PhenotypeFields at={at} />
        </EntryFold>
      </EntryCard>
    );
  },
);
ObservationCard.displayName = "ObservationCard";

export default ObservationCard;
