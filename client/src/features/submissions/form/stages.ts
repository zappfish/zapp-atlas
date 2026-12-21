/**
 * Working with ages, and with ZFIN's developmental stages, which the server
 * serves with the hours post fertilization each covers (`useStages`). A stage
 * runs from its `start_hours` up to, not including, its `end_hours`.
 */

import type { Stage } from "@/api/types";
import { minutes, type Age } from "./draft";

/** The schema's units, by the names the field gives them. */
export const AGE_UNITS: readonly { unit: Age["unit"]; label: string }[] = [
  { unit: "hour", label: "hpf" },
  { unit: "day", label: "dpf" },
  { unit: "minute", label: "minute" },
  { unit: "week", label: "week" },
  { unit: "month", label: "month" },
  { unit: "year", label: "year" },
];

/** The stage an age falls in. */
export const stageAt = (stages: Stage[], age: Age): Stage | undefined => {
  const hours = minutes(age) / 60;
  return stages.find((stage) => hours >= stage.start_hours && hours < stage.end_hours);
};

/** The hours a stage covers, as a card's title gives them. */
export const stageSpan = (stage: Stage) =>
  `${stage.start_hours} to ${stage.end_hours} hpf`;

/** An age as a card's title gives it: "72 hpf", "3 week". */
export const ageText = (age: Age) =>
  `${age.numeric_value} ${AGE_UNITS.find(({ unit }) => unit === age.unit)?.label ?? age.unit}`;
