import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { FormProvider, useForm, useFormContext } from "react-hook-form";
import { Link, useNavigate } from "react-router";
import { ApiError } from "@/api/client";
import { useGroup, useSaveExperiment, useStages } from "@/api/hooks";
import type { ExperimentOut, Study } from "@/api/types";
import ConfirmDialog from "@/components/ConfirmDialog";
import { bodyResolver, showProblems } from "@/problems";
import { sameBody, toBody } from "@/schema/bodies";
import {
  CrumbSeparator,
  Crumbs,
  FieldGrid,
  FormLayout,
  FormMain,
  FormPart,
  FormParts,
  PageHead,
  PageLead,
  PageTitle,
  TextInput,
} from "@/styles/elements";
import {
  exposuresInOrder,
  FIRST_KEY,
  givenBySave,
  newExperiment,
  observationNames,
  valuesOf,
  type Values,
} from "./draft";
import { EditorProvider, type Editor } from "./editor";
import Field from "./Field";
import FormNav from "./FormNav";
import FormSection from "./FormSection";
import GroupSections from "./GroupSections";
import SaveBar from "./SaveBar";
import { SECTIONS, type SectionSlug } from "./sections";

const studyName = (study: Study) =>
  study.nickname ?? study.publication ?? "Study";

/** Where the experiment sits: its group, then its study. */
const StudyCrumbs = ({
  groupId,
  study,
  here,
}: {
  groupId: number;
  study: Study;
  here: string;
}) => {
  const { data: group } = useGroup(groupId);
  const groupPage = `/research-groups/${groupId}`;
  const studyPage = `${groupPage}/studies/${study.id}`;

  return (
    <Crumbs aria-label="Breadcrumb">
      <Link to={groupPage}>{group?.name ?? "Group"}</Link>
      <CrumbSeparator aria-hidden="true">›</CrumbSeparator>
      <Link to={studyPage}>{studyName(study)}</Link>
      <CrumbSeparator aria-hidden="true">›</CrumbSeparator>
      <span aria-current="page">{here}</span>
    </Crumbs>
  );
};

const ExperimentName = () => {
  const { register } = useFormContext<Values>();
  return (
    <FieldGrid>
      <Field
        wide
        label="Experiment name"
        name="name"
        hint="Optional. What to call it on the study's page."
      >
        {(id, _labelId, errorProps) => (
          <TextInput
            id={id}
            placeholder="e.g. Ethanol dose response"
            {...errorProps}
            {...register("name")}
          />
        )}
      </Field>
    </FieldGrid>
  );
};

/** The experiment as the server last stored it, which the next save replaces. */
interface Stored {
  id: number;
  version: number;
  /** The form's values at that save. */
  values: Values;
}

/** A way off the form as it is, which the user is asked about. */
interface Leaving {
  /** Gets ready to go, and answers with what does. Nothing is lost until then. */
  go: () => (() => unknown) | Promise<() => unknown>;
  isPending?: boolean;
  error?: string;
}

/** What to say of a save the server did not take. */
const refusalOf = (error: Error | null, stored: Stored | null): string | undefined => {
  if (!error) return undefined;
  if (!(error instanceof ApiError)) {
    return stored
      ? "The server could not be reached. Try again in a moment."
      : "The server could not be reached. Check the study's page before saving again: the experiment may have been saved.";
  }
  if (error.status === 412) {
    return `${error.message} What you entered is still here. Reload to see the saved experiment in its place.`;
  }
  // An image uploaded to an observation after it was removed here.
  const ids = error.detail?.observation_ids;
  if (ids && stored) {
    const where = observationNames(stored.values.treatment_groups, ids).join(", ");
    return `Not saved. An image was added to ${where}, which this would delete. Reload to see it.`;
  }
  return error.message;
};

/** Does the way on from a refusal start with reading the experiment again? */
const needsReload = (error: Error | null) =>
  error instanceof ApiError &&
  (error.status === 412 || error.detail?.observation_ids !== undefined);

/**
 * The form for one experiment: its name, its treatment groups and controls,
 * and everything in them, saved together. Images are the exception, and are
 * saved from their own cards.
 *
 * Nothing here reads the form's values to render. The parts that show them
 * watch what they show, so typing in one card does not render the others.
 */
const ExperimentEditor = ({
  groupId,
  study,
  saved,
  onCreated,
  onReload,
}: {
  groupId: number;
  study: Study;
  /** Null for an experiment that has not been saved yet. */
  saved: ExperimentOut | null;
  onCreated: (id: number) => void;
  /** Reads the experiment again, and answers with what starts a new form from it. */
  onReload: () => Promise<() => void>;
}) => {
  const [active, setActive] = useState<SectionSlug>(SECTIONS[0].slug);
  const navigate = useNavigate();
  const stages = useStages();
  const save = useSaveExperiment(study.id);

  const [stored, setStored] = useState<Stored | null>(
    () => saved && { id: saved.id, version: saved.edit_version, values: valuesOf(saved) },
  );
  const form = useForm<Values>({
    defaultValues: stored ? stored.values : newExperiment(),
    resolver: bodyResolver("Experiment", (values) => exposuresInOrder(stages, values)),
    // Checked on leaving a field, then as it is corrected.
    mode: "onTouched",
    // Done here, once the card the problem is in has been opened.
    shouldFocusError: false,
  });
  // React Hook Form gives a field with no value the default at its path, and a
  // path names a place in a list. Once a row has been removed, one added in its
  // place would take what the removed row was loaded with, and save it.
  const { resetDefaultValues } = form;
  useEffect(() => resetDefaultValues({ treatment_groups: [] }), [resetDefaultValues]);

  const storedId = stored?.id ?? null;
  const lastKey = useRef(FIRST_KEY);
  const pending = useRef(new Set<string>()).current;
  const editor = useMemo<Editor>(
    () => ({
      groupId,
      studyId: study.id,
      experimentId: storedId,
      newKey: () => --lastKey.current,
      pending,
    }),
    [groupId, study.id, storedId, pending],
  );

  // -- leaving ---------------------------------------------------------------

  const hasUnsaved = () =>
    pending.size > 0 ||
    !sameBody("Experiment", form.getValues(), stored?.values ?? newExperiment());
  const [leaving, setLeaving] = useState<Leaving | null>(null);
  // Counts the answers given to the dialog, so that one can be taken back
  // while what it asked for is still being read.
  const answers = useRef(0);
  const discard = async ({ go }: Leaving) => {
    const answer = ++answers.current;
    setLeaving({ go, isPending: true });
    try {
      const finish = await go();
      if (answer !== answers.current) return;
      setLeaving(null);
      finish();
    } catch (error) {
      if (answer !== answers.current) return;
      setLeaving({ go, error: (error as Error).message });
    }
  };

  const unsaved = useRef(hasUnsaved);
  useEffect(() => {
    unsaved.current = hasUnsaved;
  });
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (unsaved.current()) event.preventDefault();
    };
    // Links within the client do not unload the page. They are caught before
    // the router hears of them, wherever on the page they are. The site's own
    // header is outside #root, and its links do unload it.
    const ask = (event: MouseEvent) => {
      const link = (event.target as Element).closest<HTMLAnchorElement>("#root a[href]");
      // One opened in a new tab leaves this page where it is.
      const isElsewhere =
        event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || link?.target;
      if (!link || isElsewhere || link.origin !== location.origin) return;
      if (!unsaved.current()) return;
      event.preventDefault();
      const { pathname, search, hash } = link;
      setLeaving({ go: () => () => navigate(`${pathname}${search}${hash}`) });
    };
    window.addEventListener("beforeunload", warn);
    document.addEventListener("click", ask, true);
    return () => {
      window.removeEventListener("beforeunload", warn);
      document.removeEventListener("click", ask, true);
    };
  }, [navigate]);

  // -- saving ----------------------------------------------------------------

  const page = useRef<HTMLDivElement>(null);
  /** Goes to the first problem, once its section and card have opened on it. */
  const showFirstProblem = () =>
    setTimeout(() => {
      const first = page.current?.querySelector<HTMLElement>(
        '[aria-invalid="true"], .field__error',
      );
      first?.scrollIntoView({ block: "center" });
      first?.focus({ preventScroll: true });
    }, 50);

  const keep = (answer: ExperimentOut) => {
    for (const [path, value] of givenBySave(form.getValues(), answer)) {
      form.setValue(path as "name", value as string);
    }
    setStored({
      id: answer.id,
      version: answer.edit_version,
      values: structuredClone(form.getValues()),
    });
    if (stored) return;
    // A new experiment's page is now the one named for it.
    onCreated(answer.id);
    navigate(`/research-groups/${groupId}/studies/${study.id}/experiments/${answer.id}`, {
      replace: true,
    });
  };

  // The button is disabled once a save is on its way, which is after the form
  // has been checked. A second click can come in between.
  const isSending = useRef(false);
  const submit = form.handleSubmit(
    (values) => {
      if (isSending.current) return;
      isSending.current = true;
      save.mutate(
        {
          body: toBody("Experiment", values),
          replaces: stored && { id: stored.id, version: stored.version },
        },
        {
          onSuccess: keep,
          // Anything the server found that the schema could not say.
          onError: (error) => {
            if (!(error instanceof ApiError)) return;
            showProblems(form.setError, error.problems, { name: "Experiment", values });
            if (error.problems.length > 0) showFirstProblem();
          },
          onSettled: () => {
            isSending.current = false;
          },
        },
      );
    },
    showFirstProblem,
  );

  const jumpTo = useCallback((slug: SectionSlug) => {
    setActive(slug);
    document.getElementById(slug)?.scrollIntoView({ behavior: "smooth" });
  }, []);

  const [experiment] = SECTIONS;
  const title = stored ? "Experiment" : "New experiment";

  return (
    <EditorProvider value={editor}>
      <FormProvider {...form}>
        <FormLayout>
          <FormNav active={active} onJump={jumpTo} />

          <FormMain>
            <StudyCrumbs groupId={groupId} study={study} here={title} />

            <PageHead>
              <PageTitle>{title}</PageTitle>
              <PageLead>
                Describe each group of fish, what it was exposed to and what was
                seen, then save the experiment as a whole.
              </PageLead>
            </PageHead>

            {/* Not a form: images and dialogs inside it are forms of their own.
                Held still while a save is on its way, as the ids it returns are
                matched to the rows by their places. */}
            <FormParts ref={page} inert={save.isPending}>
              <FormSection
                slug={experiment.slug}
                title={experiment.label}
                step={1}
                isActive={active === experiment.slug}
              >
                <ExperimentName />
              </FormSection>
              <GroupSections active={active} />
            </FormParts>

            <FormPart onSubmit={submit} aria-label="Experiment">
              <SaveBar
                baseline={stored?.values ?? null}
                problem={refusalOf(save.error, stored)}
                isPending={save.isPending}
                onReload={
                  needsReload(save.error)
                    ? () => setLeaving({ go: onReload })
                    : undefined
                }
              />
            </FormPart>
          </FormMain>
        </FormLayout>

        <ConfirmDialog
          open={leaving !== null}
          title="Discard changes"
          message="What you entered since the last save will be lost, with any image not uploaded."
          confirmLabel="Discard changes"
          pendingLabel="Reading…"
          isPending={leaving?.isPending}
          error={leaving?.error}
          onConfirm={() => leaving && void discard(leaving)}
          onClose={() => {
            answers.current++;
            setLeaving(null);
          }}
        />
      </FormProvider>
    </EditorProvider>
  );
};

export default ExperimentEditor;
