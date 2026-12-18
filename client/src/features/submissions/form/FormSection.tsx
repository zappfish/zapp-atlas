import type { ReactNode } from "react";
import {
  FormSectionBody,
  FormSectionBox,
  FormSectionHead,
  FormSectionHeading,
  FormSectionTitle,
  FormSectionToggle,
  SectionEyebrow,
  VisuallyHidden,
} from "@/styles/elements";
import { useFold } from "./fold";

/**
 * One section of the form. Collapsible, so a curator can fold away
 * what they have finished and keep the rest reachable.
 */
const FormSection = ({
  slug,
  title,
  step,
  isActive,
  hasProblem = false,
  children,
}: {
  /** Anchor id, so the nav can scroll to it. */
  slug: string;
  title: string;
  step: number;
  /** The section the nav points at. */
  isActive: boolean;
  /** Something in the section has to be fixed before the form can be saved. */
  hasProblem?: boolean;
  children?: ReactNode;
}) => {
  const { isOpen: open, toggle } = useFold(true, hasProblem);

  return (
    <FormSectionBox id={slug} isOpen={open} isActive={isActive}>
      <FormSectionHead>
        <FormSectionHeading>
          <SectionEyebrow>Section {step}</SectionEyebrow>
          <FormSectionTitle>{title}</FormSectionTitle>
        </FormSectionHeading>
        <FormSectionToggle
          type="button"
          aria-expanded={open}
          aria-controls={`${slug}-body`}
          onClick={toggle}
        >
          <span aria-hidden="true">{open ? "⌃" : "⌄"}</span>
          <VisuallyHidden>
            {open ? `Collapse ${title}` : `Expand ${title}`}
          </VisuallyHidden>
        </FormSectionToggle>
      </FormSectionHead>

      {/* Hidden, not removed: a field that leaves the page leaves the form. */}
      <FormSectionBody id={`${slug}-body`} hidden={!open}>
        {children}
      </FormSectionBody>
    </FormSectionBox>
  );
};

export default FormSection;
