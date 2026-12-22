import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { ApiError } from "@/api/client";
import {
  useDeleteExperiment,
  useDeleteStudy,
  useGroupDashboard,
  useLookAtExperiment,
  useReplaceStudy,
  useStudy,
} from "@/api/hooks";
import type { Experiment } from "@/api/types";
import ConfirmDialog from "@/components/ConfirmDialog";
import RecordDetail from "@/components/RecordDetail";
import RecordSection, { type Row } from "@/components/RecordSection";
import RowMenu, { RowMenuItem } from "@/components/RowMenu";
import { PencilIcon, TrashIcon } from "@/components/icons";
import { RowActions, RowIconButton, RowIconLink } from "@/styles/elements";
import EditStudyForm from "./EditStudyForm";
import { ownFields } from "./studyFields";

const count = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`;

/** An experiment goes by its name, or by its place in the study. */
const toRows = (here: string, experiments: Experiment[]): Row[] =>
  experiments.map((experiment, i) => ({
    id: experiment.id,
    label: experiment.name ?? `Experiment ${i + 1}`,
    sublabel: count(experiment.treatment_groups?.length ?? 0, "treatment group"),
    href: `${here}/${experiment.id}`,
  }));

/** What goes with an experiment that is removed. */
const contents = (experiment: Experiment) => {
  const groups = experiment.treatment_groups ?? [];
  const observations = groups.flatMap((group) => group.observations ?? []);
  const images = observations.flatMap((observation) => observation.images ?? []);
  return `${count(groups.length, "treatment group")}, ${count(observations.length, "observation")} and ${count(images.length, "image")}`;
};

/** The study's experiments. One is opened to change it, or to add to it. */
const Experiments = ({
  groupId,
  studyId,
  experiments,
}: {
  groupId: number;
  studyId: number;
  experiments: Experiment[];
}) => {
  const [removing, setRemoving] = useState<Row | null>(null);
  const deleteExperiment = useDeleteExperiment(studyId);
  // The experiment as it stood when its removal was asked about. It is
  // removed as of that version, so one saved since is not removed unseen.
  const look = useLookAtExperiment();
  const isStale =
    deleteExperiment.error instanceof ApiError && deleteExperiment.error.status === 412;
  const here = `/research-groups/${groupId}/studies/${studyId}/experiments`;
  const rows = toRows(here, experiments);

  const addLink = (
    <Link className="btn btn--secondary" to={`${here}/new`}>
      + New experiment
    </Link>
  );

  return (
    <>
      <RecordSection
        id="experiments"
        title="Experiments"
        rows={rows}
        emptyTitle="No experiments yet"
        emptyText="Add an experiment to describe the fish, what they were exposed to and what was seen."
        emptyAction={addLink}
        // With rows, the link moves up beside the title, as on the group's page.
        actions={rows.length > 0 ? addLink : undefined}
        rowActions={(row) => (
          <>
            <RowIconLink to={row.href ?? ""} aria-label={`Open ${row.label}`} title="Open">
              <PencilIcon />
            </RowIconLink>
            <RowIconButton
              isDanger
              onClick={() => {
                setRemoving(row);
                look.mutate(row.id);
              }}
              aria-label={`Remove ${row.label}`}
              title="Remove"
            >
              <TrashIcon />
            </RowIconButton>
          </>
        )}
      />

      <ConfirmDialog
        open={removing !== null}
        title="Remove experiment"
        message={
          look.data
            ? `Remove ${removing?.label ?? "this experiment"}, with its ${contents(look.data)}? Image files are deleted too.`
            : `Remove ${removing?.label ?? "this experiment"}?`
        }
        isPending={deleteExperiment.isPending}
        isReady={look.data !== undefined}
        error={
          look.error?.message ??
          (isStale
            ? "It has been saved since you opened this. This is what it holds now."
            : deleteExperiment.error?.message)
        }
        onConfirm={() =>
          look.data &&
          deleteExperiment.mutate(
            { id: look.data.id, version: look.data.edit_version },
            {
              onSuccess: () => setRemoving(null),
              // Asked again, of the experiment as it is now.
              onError: (error) => {
                if (error instanceof ApiError && error.status === 412) {
                  look.mutate(look.data.id);
                }
              },
            },
          )
        }
        onClose={() => {
          deleteExperiment.reset();
          look.reset();
          setRemoving(null);
        }}
      />
    </>
  );
};

const StudyDetail = ({
  groupId,
  studyId,
}: {
  groupId: number;
  studyId: number;
}) => {
  const { group, members } = useGroupDashboard(groupId);
  const { isPending, error, data } = useStudy(studyId);
  const [editing, setEditing] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [changingVisibility, setChangingVisibility] = useState(false);
  const deleteStudy = useDeleteStudy(groupId);
  const replaceStudy = useReplaceStudy(groupId, studyId);
  const navigate = useNavigate();

  if (error) return <p>This study is not available.</p>;

  const name = data?.nickname ?? data?.publication ?? undefined;
  // `status` says who may read the study: a draft is its group's alone.
  const isPrivate = data?.status === "draft";
  const visibilityAction = isPrivate ? "Make public" : "Make private";

  const confirmRemove = () =>
    deleteStudy.mutate(studyId, {
      onSuccess: () => navigate(`/research-groups/${groupId}#studies`),
    });

  return (
    <>
      <RecordDetail
        groupId={groupId}
        groupName={group?.name}
        section="studies"
        sectionLabel="Studies"
        title={name}
        isPending={isPending}
        fields={
          data
            ? [
                {
                  label: "Publication",
                  value: data.publication ?? "Unpublished",
                  mono: Boolean(data.publication),
                },
                ...(data.nickname
                  ? [{ label: "Nickname", value: data.nickname }]
                  : []),
                ...(data.description
                  ? [{ label: "Description", value: data.description }]
                  : []),
                ...(data.lab ? [{ label: "ZFIN lab", value: data.lab, mono: true }] : []),
                ...(data.annotators?.length
                  ? [
                      {
                        label: "Entered by",
                        // A member's name where the group has it, and the
                        // ORCID that was recorded otherwise.
                        value: data.annotators
                          .map(
                            (orcid) =>
                              members.find((each) => each.member === orcid)
                                ?.name ?? orcid,
                          )
                          .join(", "),
                      },
                    ]
                  : []),
                {
                  label: "Visibility",
                  value: isPrivate
                    ? "Private, visible to this group only"
                    : "Public, visible to everyone",
                },
              ]
            : []
        }
        actions={
          <RowActions>
            <button
              className="btn btn--secondary"
              type="button"
              onClick={() => setChangingVisibility(true)}
            >
              {visibilityAction}
            </button>
            <RowMenu label={`Actions for ${name ?? "this study"}`}>
              <RowMenuItem
                icon={<PencilIcon />}
                label="Edit"
                onClick={() => setEditing(true)}
              />
              <RowMenuItem
                icon={<TrashIcon />}
                label="Remove"
                danger
                onClick={() => setRemoving(true)}
              />
            </RowMenu>
          </RowActions>
        }
      />

      {data && (
        <Experiments
          groupId={groupId}
          studyId={studyId}
          experiments={data.experiments ?? []}
        />
      )}

      {data && (
        <EditStudyForm
          groupId={groupId}
          study={data}
          open={editing}
          onClose={() => setEditing(false)}
        />
      )}

      {data && (
        <ConfirmDialog
          open={changingVisibility}
          title={visibilityAction}
          message={
            isPrivate
              ? `Make ${name ?? "this study"} public? Anyone will be able to see it, with its experiments, observations and images.`
              : `Make ${name ?? "this study"} private? Only members of ${group?.name ?? "its research group"} will be able to see it.`
          }
          confirmLabel={visibilityAction}
          pendingLabel="Saving…"
          danger={false}
          isPending={replaceStudy.isPending}
          error={replaceStudy.error?.message}
          onConfirm={() =>
            replaceStudy.mutate(
              { ...ownFields(data), status: isPrivate ? "published" : "draft" },
              { onSuccess: () => setChangingVisibility(false) },
            )
          }
          onClose={() => {
            replaceStudy.reset();
            setChangingVisibility(false);
          }}
        />
      )}

      <ConfirmDialog
        open={removing}
        title="Remove study"
        message={`Remove ${name ?? "this study"}, with its experiments, observations and images?`}
        isPending={deleteStudy.isPending}
        error={deleteStudy.error?.message}
        onConfirm={confirmRemove}
        onClose={() => {
          deleteStudy.reset();
          setRemoving(false);
        }}
      />
    </>
  );
};

export default StudyDetail;
