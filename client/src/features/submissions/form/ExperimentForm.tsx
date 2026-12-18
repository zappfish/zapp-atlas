import { useState } from "react";
import { ApiError } from "@/api/client";
import { useExperiment, useStudy } from "@/api/hooks";
import type { ExperimentOut } from "@/api/types";
import ExperimentEditor from "./ExperimentEditor";
import "./form.css";

/** What the page was opened on, which stays as it was read while it is edited. */
interface Opened {
  /** The id in the address when it was opened; null for a new experiment. */
  from: number | null;
  /** Its id now: a new experiment gets one when it is first saved. */
  id: number | null;
  saved: ExperimentOut | null;
  /** Counts the times it was read afresh, each of which starts a new form. */
  visit: number;
}

const failed = (error: Error, what: string) =>
  error instanceof ApiError && error.status === 404
    ? `This ${what} is not available.`
    : error.message;

/**
 * One experiment of a study, opened from its page or being added to it.
 *
 * The form starts from the experiment as the server has it now, and from then
 * on is left alone: a later read does not go over what has been typed, and
 * the first save, which gives a new experiment an address of its own, does not
 * start the form again.
 */
const ExperimentForm = ({
  groupId,
  studyId,
  experimentId,
}: {
  groupId: number;
  studyId: number;
  /** Null for an experiment being created. */
  experimentId: number | null;
}) => {
  const study = useStudy(studyId);
  const experiment = useExperiment(experimentId);
  const [opened, setOpened] = useState<Opened | null>(null);

  const isOpened =
    opened !== null && (experimentId === opened.from || experimentId === opened.id);

  if (!isOpened) {
    if (study.error) return <p>{failed(study.error, "study")}</p>;
    if (experiment.error) return <p>{failed(experiment.error, "experiment")}</p>;
    if (!study.data) return null;
    // What an earlier visit left in the cache may have been saved over since.
    if (experimentId !== null && !(experiment.data && experiment.isFetchedAfterMount)) {
      return null;
    }
    const belongs =
      study.data.research_group === groupId &&
      (experimentId === null ||
        study.data.experiments?.some((each) => each.id === experimentId));
    if (!belongs) {
      return study.isFetching ? null : <p>This experiment is not available.</p>;
    }
    setOpened({
      from: experimentId,
      id: experimentId,
      saved: experimentId === null ? null : experiment.data!,
      visit: (opened?.visit ?? 0) + 1,
    });
    return null;
  }

  if (!study.data) return null;

  const reload = async () => {
    const { data, error } = await experiment.refetch();
    if (!data || error) throw error ?? new Error("The experiment could not be read");
    return () =>
      setOpened({ from: data.id, id: data.id, saved: data, visit: opened.visit + 1 });
  };

  return (
    <ExperimentEditor
      key={opened.visit}
      groupId={groupId}
      study={study.data}
      saved={opened.saved}
      onCreated={(id) => setOpened({ ...opened, id })}
      onReload={reload}
    />
  );
};

export default ExperimentForm;
