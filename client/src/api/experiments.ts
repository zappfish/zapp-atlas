import type { Body } from "@/schema/bodies";

import { get, send } from "./client";
import type { ExperimentOut } from "./types";

/**
 * The version of an experiment a save or a removal is made from. The server
 * refuses one made from a version that someone has saved over since.
 */
const asOf = (version: number) => ({ "If-Experiment-Version": String(version) });

/** An experiment as a save left it. */
const saved = (stored: ExperimentOut | null): ExperimentOut => {
  if (stored === null) throw new Error("The server did not return the saved experiment");
  return stored;
};

/** An experiment with everything it owns, and how many times it has been saved. */
export const fetchExperiment = (experimentId: number, signal?: AbortSignal) =>
  get<ExperimentOut>(`/experiments/${experimentId}`, signal);

export const createExperiment = async (studyId: number, body: Body<"Experiment">) =>
  saved(await send<ExperimentOut>("POST", `/studies/${studyId}/experiments`, body));

/** What is sent is what the experiment becomes. Only its images are left alone. */
export const replaceExperiment = async (
  experimentId: number,
  version: number,
  body: Body<"Experiment">,
) =>
  saved(
    await send<ExperimentOut>(
      "PUT",
      `/experiments/${experimentId}`,
      body,
      undefined,
      asOf(version),
    ),
  );

export const deleteExperiment = (experimentId: number, version: number) =>
  send<null>("DELETE", `/experiments/${experimentId}`, undefined, undefined, asOf(version));
