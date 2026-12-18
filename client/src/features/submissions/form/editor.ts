import { createContext, useContext, useEffect, useId } from "react";
import { useExperiment } from "@/api/hooks";
import type { Image } from "@/api/types";

/** What every card of the experiment's page needs to know of the page. */
export interface Editor {
  groupId: number;
  studyId: number;
  /** Null until the experiment is first saved. */
  experimentId: number | null;
  /** A key for a new treatment group, never given out twice. */
  newKey: () => number;
  /** The images with something chosen or typed and not saved, by an id of each card. */
  pending: Set<string>;
}

const EditorContext = createContext<Editor | null>(null);
export const EditorProvider = EditorContext.Provider;

export const useEditor = (): Editor => {
  const editor = useContext(EditorContext);
  if (!editor) throw new Error("Used outside the experiment's page");
  return editor;
};

/** Counts this card among what leaving the page would lose. */
export const usePending = (isPending: boolean) => {
  const { pending } = useEditor();
  const id = useId();
  useEffect(() => {
    if (!isPending) return;
    pending.add(id);
    return () => void pending.delete(id);
  }, [pending, id, isPending]);
};

/**
 * The images saved for an observation. They are read from the server and are
 * no part of the form's values: each is saved on its own.
 */
export const useSavedImages = () => {
  const { experimentId } = useEditor();
  const { data } = useExperiment(experimentId);
  return (observationId: number | null | undefined): Image[] =>
    (data?.treatment_groups ?? [])
      .flatMap((group) => group.observations ?? [])
      .find((observation) => observation.id === observationId)?.images ?? [];
};
