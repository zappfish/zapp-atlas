/**
 * The experiment being edited: its values, the rows it starts with, and what
 * a save changes in it.
 */

import type { ExperimentOut, Stage } from "@/api/types";
import { describeFish } from "@/fish";
import type { Problem } from "@/problems";
import { toBody, type Body } from "@/schema/bodies";
import type { ControlTypeEnum, DevelopmentalTimeUnitEnum } from "@/schema";

export type Values = Body<"Experiment">;
export type Group = Values["treatment_groups"][number];
export type Exposure = Group["exposures"][number];
export type Observation = Group["observations"][number];
export type Stressor = NonNullable<Exposure["stressors"]>[number];
export type Vehicle = NonNullable<Exposure["vehicles"]>[number];
export type Phenotype = NonNullable<Observation["phenotypes"]>[number];
export type ControlType = `${ControlTypeEnum}`;
export type Age = { numeric_value: number; unit: `${DevelopmentalTimeUnitEnum}` };

/** Where a row is among the form's values. */
export type GroupPath = `treatment_groups.${number}`;
export type ExposurePath = `${GroupPath}.exposures.${number}`;
export type ObservationPath = `${GroupPath}.observations.${number}`;

// -- what a new row starts with ----------------------------------------------

/** A vehicle has to say what it is, which a blank one does not yet. */
export const BLANK_VEHICLE = {} as Vehicle;

/** The commonest route, and its regimen. */
const ROUTE: Exposure = {
  route: "aquatic_environment",
  regimen: { exposure_regimen_type: "continuous" },
};

export const newExposure = (): Exposure => ({
  ...ROUTE,
  stressors: [{}],
  vehicles: [BLANK_VEHICLE],
});

export const newObservation = (): Observation => ({ phenotypes: [{}] });

/**
 * A group with standard rearing. `key` stands in for its id until the server
 * gives it one, so that an observation can name it as a control before then.
 */
export const newGroup = (key: number): Group => ({
  id: key,
  standard_rearing_condition: true,
  exposures: [],
  observations: [],
});

/** A vehicle control is exposed, to the vehicle alone. */
export const newControl = (key: number, role: ControlType): Group => ({
  ...newGroup(key),
  control_type: role,
  exposures:
    role === "vehicle_control" ? [{ ...ROUTE, vehicles: [BLANK_VEHICLE] }] : [],
});

/** The key of the group a new experiment starts with. Later ones count down from it. */
export const FIRST_KEY = -1;

export const newExperiment = (): Values => ({ treatment_groups: [newGroup(FIRST_KEY)] });

/** A saved experiment as the form's values. Its version is kept beside them. */
export const valuesOf = (stored: ExperimentOut): Values => {
  const experiment: Partial<ExperimentOut> = { ...stored };
  delete experiment.edit_version;
  return toBody("Experiment", experiment);
};

// -- what a save gives a draft -----------------------------------------------

/** Has the server given this row an id? A new group's key is below zero. */
export const isSavedId = (id: number | null | undefined): id is number =>
  id != null && id > 0;

/**
 * What to set in a draft once it is saved, each as a path and its value: the
 * ids its new rows were given, and the controls that were named by key.
 *
 * The server answers with the rows in the order they were sent, so a row's
 * place says which it is.
 */
export const givenBySave = (draft: Values, stored: ExperimentOut): [string, unknown][] => {
  const given: [string, unknown][] = [];
  const idOf = new Map<number, number>();
  const take = (path: string, id: number | null | undefined, saved: number | undefined) => {
    if (saved === undefined) throw new Error(`The server returned no row for ${path}`);
    if (id != null) idOf.set(id, saved);
    if (id !== saved) given.push([`${path}.id`, saved]);
  };

  draft.treatment_groups.forEach((group, i) => {
    const at = `treatment_groups.${i}`;
    const saved = stored.treatment_groups?.[i];
    take(at, group.id, saved?.id);
    group.exposures.forEach((each, j) =>
      take(`${at}.exposures.${j}`, each.id, saved?.exposures?.[j]?.id),
    );
    group.observations.forEach((each, j) =>
      take(`${at}.observations.${j}`, each.id, saved?.observations?.[j]?.id),
    );
  });

  // After every group has its id: a control can be one later in the list.
  draft.treatment_groups.forEach((group, i) =>
    group.observations.forEach(({ controls }, j) => {
      if (controls?.some((key) => key < 0)) {
        given.push([
          `treatment_groups.${i}.observations.${j}.controls`,
          controls.map((key) => idOf.get(key) ?? key),
        ]);
      }
    }),
  );
  return given;
};

// -- naming the groups -------------------------------------------------------

export const ROLES: Record<ControlType, string> = {
  negative_control: "Negative control / untreated",
  vehicle_control: "Vehicle control",
};

/** What each group is called on the page: controls are counted apart. */
export const groupNames = (groups: Group[]): string[] => {
  let treated = 0;
  let controls = 0;
  return groups.map((group) =>
    group.control_type ? `Control ${++controls}` : `Treatment group ${++treated}`,
  );
};

export interface ControlOption {
  id: number;
  label: string;
}

/** The groups an observation can be compared with, told apart by role and fish. */
export const controlOptions = (groups: Group[]): ControlOption[] => {
  const names = groupNames(groups);
  return groups.flatMap((group, i) =>
    group.control_type && group.id != null
      ? [
          {
            id: group.id,
            label: [
              names[i],
              ROLES[group.control_type],
              group.fish && describeFish(group.fish),
            ]
              .filter(Boolean)
              .join(" • "),
          },
        ]
      : [],
  );
};

/** The observations that name a group as a control, as the page calls them. */
export const comparedWith = (groups: Group[], id: number): string[] => {
  const names = groupNames(groups);
  return groups.flatMap((group, i) =>
    group.observations.flatMap((observation, j) =>
      observation.controls?.includes(id) ? [`Observation ${j + 1} of ${names[i]}`] : [],
    ),
  );
};

/** Saved observations by id, as the page called them when they were saved. */
export const observationNames = (groups: Group[], ids: number[]): string[] => {
  const names = groupNames(groups);
  return groups.flatMap((group, i) =>
    group.observations.flatMap((observation, j) =>
      observation.id != null && ids.includes(observation.id)
        ? [`Observation ${j + 1} of ${names[i]}`]
        : [],
    ),
  );
};

// -- what the schema cannot say ----------------------------------------------

/** As the server counts them (`api/stages.py`): a month is 30 days, a year 365. */
const MINUTES: Record<Age["unit"], number> = {
  minute: 1,
  hour: 60,
  day: 24 * 60,
  week: 7 * 24 * 60,
  month: 30 * 24 * 60,
  year: 365 * 24 * 60,
};

export const minutes = (age: Age) => age.numeric_value * MINUTES[age.unit];

const isAge = (age: unknown): age is Age =>
  typeof (age as Age | null | undefined)?.numeric_value === "number";

/**
 * An exposure does not end before it started. The schema holds each age and
 * stage on its own, so it is said here, and by the server. The ages are
 * compared, and the stages, each pair without the other. `stages` is in
 * order, earliest first.
 */
export const exposuresInOrder = (stages: Stage[], values: Values): Problem[] => {
  const order = (id: string | null | undefined) =>
    stages.findIndex((each) => each.stage_id === id);

  return values.treatment_groups.flatMap((group, i) =>
    group.exposures.flatMap((exposure, j) => {
      const path = ["treatment_groups", i, "exposures", j];
      const { exposure_start_time: from, exposure_end_time: to } = exposure;
      const first = order(exposure.exposure_start_stage);
      const last = order(exposure.exposure_end_stage);
      const problems: Problem[] = [];
      // Within a millionth, so 0.1 days is not before 144 minutes.
      if (isAge(from) && isAge(to) && minutes(to) < minutes(from) * (1 - 1e-6)) {
        problems.push({
          path: [...path, "exposure_end_time"],
          message: "Must not be before the start.",
        });
      }
      if (first >= 0 && last >= 0 && last < first) {
        problems.push({
          path: [...path, "exposure_end_stage"],
          message: "Must not be before the start stage.",
        });
      }
      return problems;
    }),
  );
};
