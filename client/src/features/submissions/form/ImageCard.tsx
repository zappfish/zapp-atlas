import { useEffect, useRef, useState } from "react";
import { FormProvider, useForm, useFormContext, useWatch } from "react-hook-form";
import { ApiError } from "@/api/client";
import { useDeleteImage, useReplaceImage, useUploadImage } from "@/api/hooks";
import { imageUrl } from "@/api/images";
import type { Image } from "@/api/types";
import ConfirmDialog from "@/components/ConfirmDialog";
import { bodyResolver, refusal, showProblems } from "@/problems";
import { ImageScopeEnum } from "@/schema";
import { mergeBody, sameBody, toBody, type Body } from "@/schema/bodies";
import {
  EntryActions,
  EntryBody,
  EntryForm,
  EntryHead,
  EntryRemove,
  EntryStatus,
  EntryTitle,
  EntryMeta,
  PreviewImage,
  RadioGroup,
  RadioLabel,
  Upload,
  UploadChosen,
} from "@/styles/elements";
import { useEditor, usePending } from "./editor";
import Field from "./Field";
import { ImageUpload, Measure } from "./imageEntry";
import { MEASURES } from "./measures";
import { UPLOAD_INFO } from "./explanations";

type Values = Body<"Image">;

const SCOPES: { value: `${ImageScopeEnum}`; label: string }[] = [
  { value: "whole_organism", label: "The whole fish" },
  { value: "partial_organism", label: "Part of the fish" },
];

/** What is said about an image, whether or not its file is uploaded yet. */
const Description = () => {
  const { register } = useFormContext<Values>();
  return (
    <EntryMeta>
      {MEASURES.map(({ slot, ...measure }) => (
        <Measure key={slot} {...measure} name={slot} />
      ))}

      <Field label="What the image shows" labels="value">
        {(_id, labelId) => (
          <RadioGroup role="radiogroup" aria-labelledby={labelId}>
            {SCOPES.map((option) => (
              <RadioLabel key={option.value}>
                <input
                  type="radio"
                  value={option.value}
                  {...register("image_scope")}
                />
                {option.label}
              </RadioLabel>
            ))}
          </RadioGroup>
        )}
      </Field>
    </EntryMeta>
  );
};

/**
 * One image of an observation, saved on its own. A new one is a file and
 * what is said about it, uploaded together; a saved one's file stays as it
 * was uploaded, and what is said about it can be changed. It is a form apart
 * from the experiment's, and neither save sends the other.
 */
const ImageCard = ({
  n,
  observationId,
  saved,
  onLeave,
}: {
  n: number;
  observationId: number;
  /** Absent for an image that has not been uploaded yet. */
  saved?: Image;
  /** An image that was never uploaded is discarded, or uploaded and listed anew. */
  onLeave?: () => void;
}) => {
  const [file, setFile] = useState<File | null>(null);
  const [missing, setMissing] = useState(false);
  const [removing, setRemoving] = useState(false);

  const { studyId, experimentId } = useEditor();
  const upload = useUploadImage(studyId, experimentId!, observationId);
  const replace = useReplaceImage(studyId, experimentId!, saved?.id ?? 0);
  const remove = useDeleteImage(studyId, experimentId!);
  const save = saved ? replace : upload;

  const form = useForm<Values>({
    defaultValues: saved ? toBody("Image", saved) : {},
    resolver: bodyResolver("Image"),
  });
  const entered = useWatch({ control: form.control });
  const isSaved = saved && sameBody("Image", entered, saved);
  const isPending = saved ? !isSaved : file !== null || !sameBody("Image", entered, {});
  usePending(isPending);

  // The image as the form last took it. When it is read again and has changed,
  // the form takes the change, except where something else is entered.
  const base = useRef(saved);
  const { getValues, setValue } = form;
  useEffect(() => {
    if (!saved || !base.current || saved === base.current) return;
    const merged = mergeBody("Image", {
      base: base.current,
      latest: saved,
      entered: getValues(),
    });
    const slots = Object.keys({ ...toBody("Image", base.current), ...merged });
    for (const slot of slots as (keyof Values)[]) {
      setValue(slot, merged[slot] ?? null);
    }
    base.current = saved;
  }, [saved, getValues, setValue]);

  // A second click can come before the button is disabled.
  const isSending = useRef(false);
  const submit = form.handleSubmit((values) => {
    if (isSending.current) return;
    const description = toBody("Image", values);
    // Anything the server found that the schema could not say.
    const onError = (error: Error) => {
      if (error instanceof ApiError) {
        showProblems(form.setError, error.problems, { name: "Image", values });
      }
    };
    const onSettled = () => {
      isSending.current = false;
    };
    if (base.current) {
      isSending.current = true;
      replace.mutate({ base: base.current, entered: description }, { onError, onSettled });
    } else if (file) {
      isSending.current = true;
      upload.mutate({ file, description }, { onSuccess: onLeave, onError, onSettled });
    } else {
      setMissing(true);
    }
  });

  return (
    <FormProvider {...form}>
      <EntryForm onSubmit={submit} aria-label={`Image ${n}`}>
        {/* Held still while it is sent: what is typed after that is not in it. */}
        <EntryHead inert={save.isPending}>
          <EntryTitle>Image {n}</EntryTitle>
          <EntryRemove
            type="button"
            onClick={saved || isPending ? () => setRemoving(true) : onLeave}
          >
            Remove
          </EntryRemove>
        </EntryHead>

        <EntryBody inert={save.isPending}>
          {saved ? (
            <Upload>
              <UploadChosen>
                {/* Fetched when its observation is opened, not with the page. */}
                <PreviewImage
                  src={imageUrl(saved.id)}
                  alt={`Image ${n}`}
                  loading="lazy"
                />
              </UploadChosen>
            </Upload>
          ) : (
            <ImageUpload
              onChoose={(chosen) => {
                setFile(chosen);
                setMissing(false);
              }}
              error={missing ? "Choose an image." : undefined}
              info={<p>{UPLOAD_INFO}</p>}
            />
          )}

          <Description />
        </EntryBody>

        <EntryActions>
          <EntryStatus role="status">
            {refusal(form.formState) ??
              save.error?.message ??
              (!saved
                ? "Not uploaded yet."
                : isSaved
                  ? "Saved."
                  : "Changes not saved.")}
          </EntryStatus>
          <button className="btn btn--primary" type="submit" disabled={save.isPending}>
            {save.isPending ? "Saving…" : saved ? "Save image" : "Upload image"}
          </button>
        </EntryActions>

        {/* Inside the card, so that one card still directly follows another. */}
        <ConfirmDialog
          open={removing}
          title="Remove image"
          message={
            saved
              ? `Remove image ${n} and its file?`
              : `Remove image ${n}? It has not been uploaded, and what you entered will be lost.`
          }
          isPending={remove.isPending}
          error={remove.error?.message}
          onConfirm={() => (saved ? remove.mutate(saved.id) : onLeave?.())}
          onClose={() => {
            remove.reset();
            setRemoving(false);
          }}
        />
      </EntryForm>
    </FormProvider>
  );
};

export default ImageCard;
