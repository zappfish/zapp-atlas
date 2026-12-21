/** The experiment page's sections, in the order they are filled. */
export const SECTIONS = [
  { slug: "experiment", label: "Experiment Information" },
  { slug: "groups", label: "Treatment Groups" },
  { slug: "controls", label: "Controls" },
] as const;

export type SectionSlug = (typeof SECTIONS)[number]["slug"];

/**
 * Where a section stands. Derived from its fields; the rail reads it, and
 * nothing else decides it. It is a guide: none of them stops a save.
 */
export type SectionStatus =
  | "not-started"
  | "in-progress"
  | "complete"
  | "has-errors";

export const STATUS_LABELS: Record<SectionStatus, string> = {
  complete: "Complete",
  "in-progress": "In progress",
  "not-started": "Not started",
  "has-errors": "Has errors",
};
