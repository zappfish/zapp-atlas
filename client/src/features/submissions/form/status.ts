import type { Group, Values } from "./draft";
import type { SectionSlug, SectionStatus } from "./sections";

/** A group that says which fish, and what was done to them or seen in them. */
const isDescribed = (group: Group) =>
  Boolean(group.fish) && group.exposures.length + group.observations.length > 0;

const isStarted = (group: Group) =>
  Boolean(group.fish) || group.exposures.length + group.observations.length > 0;

/** Where each section of the experiment's page stands, from what has been entered. */
export const sectionStatuses = (values: Values): Record<SectionSlug, SectionStatus> => {
  const treated = values.treatment_groups.filter((group) => !group.control_type);
  const controls = values.treatment_groups.filter((group) => group.control_type);
  return {
    experiment: values.name?.trim() ? "complete" : "not-started",
    groups:
      treated.length > 0 && treated.every(isDescribed)
        ? "complete"
        : treated.some(isStarted)
          ? "in-progress"
          : "not-started",
    // Which control it was is all that is asked of one.
    controls: controls.length > 0 ? "complete" : "not-started",
  };
};
