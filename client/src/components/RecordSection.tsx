import { useState, type ReactNode } from "react";
import {
  Count,
  Empty,
  EmptyError,
  EmptyText,
  EmptyTitle,
  MoreButton,
  RowActions,
  Row as RowBox,
  RowLabel,
  RowLink,
  RowMain,
  RowSub,
  Rows,
  Section,
  SectionHead,
  SectionTitle,
  SectionTools,
  SkeletonRow,
} from "@/styles/elements";

/**
 * Fish tank and chemical cabinet: one component, different rows. The caller
 * maps its data to `Row`, so this knows nothing about fish or chemicals.
 */

export interface Row {
  id: number;
  label: string;
  sublabel?: string;
  /** The record's own page: the whole row links to it. */
  href?: string;
}

/** Rows shown before "View more". */
const VISIBLE = 4;

const RecordRow = ({ row, actions }: { row: Row; actions?: ReactNode }) => (
  <RowBox className={row.href ? "dash-row--linked" : undefined}>
    {row.href && <RowLink to={row.href} aria-label={row.label} />}
    <RowMain>
      <RowLabel>
        {row.label}
        {row.sublabel && <RowSub>{row.sublabel}</RowSub>}
      </RowLabel>
    </RowMain>
    {actions && <RowActions>{actions}</RowActions>}
  </RowBox>
);

const EmptyState = ({
  title,
  text,
  action,
}: {
  title?: string;
  text: string;
  action?: ReactNode;
}) => (
  <Empty>
    {title && <EmptyTitle>{title}</EmptyTitle>}
    <EmptyText>{text}</EmptyText>
    {action}
  </Empty>
);

/** In place of the rows, so a failed load is not mistaken for an empty one. */
const LoadError = ({ title, onRetry }: { title: string; onRetry?: () => void }) => (
  <Empty role="alert">
    <EmptyError>Couldn&rsquo;t load the {title.toLowerCase()}.</EmptyError>
    {onRetry && (
      <MoreButton type="button" onClick={onRetry}>
        Try again
      </MoreButton>
    )}
  </Empty>
);

// Holds the section's height while it loads, so arriving rows do not push the
// page down. Fewer than VISIBLE, since most groups hold a handful of records
// and overshooting leaves a gap to collapse.
const SKELETON_ROWS = 2;

const Skeleton = () => (
  <Rows aria-hidden="true">
    {Array.from({ length: SKELETON_ROWS }, (_, i) => (
      <SkeletonRow key={i} />
    ))}
  </Rows>
);

const RecordSection = ({
  id,
  title,
  rows,
  emptyText,
  emptyTitle,
  emptyAction,
  isPending = false,
  error = null,
  onRetry,
  actions,
  rowActions,
}: {
  /** Anchor id, so the sidebar's section links land here. */
  id: string;
  title: string;
  rows: Row[];
  /** Unused while pending. */
  emptyText?: string;
  /** Title and action inside the empty box, as Submissions lays it out. */
  emptyTitle?: string;
  emptyAction?: ReactNode;
  isPending?: boolean;
  error?: Error | null;
  onRetry?: () => void;
  /** Section-level controls, such as an add button. */
  actions?: ReactNode;
  /** A row's menu, built by the caller from the record it came from. */
  rowActions?: (row: Row) => ReactNode;
}) => {
  const [expanded, setExpanded] = useState(false);

  const hidden = rows.length - VISIBLE;
  const shown = expanded ? rows : rows.slice(0, VISIBLE);

  return (
    <Section id={id}>
      <SectionHead>
        <SectionTitle>
          {title}
          {!isPending && !error && rows.length > 0 && <Count>{rows.length}</Count>}
        </SectionTitle>
        {actions && <SectionTools>{actions}</SectionTools>}
      </SectionHead>

      {isPending ? (
        <Skeleton />
      ) : error ? (
        <LoadError title={title} onRetry={onRetry} />
      ) : rows.length === 0 ? (
        <EmptyState
          title={emptyTitle}
          text={emptyText ?? ""}
          action={emptyAction}
        />
      ) : (
        <>
          <Rows>
            {shown.map((row) => (
              <RecordRow key={row.id} row={row} actions={rowActions?.(row)} />
            ))}
          </Rows>

          {hidden > 0 && (
            <MoreButton type="button" onClick={() => setExpanded(!expanded)}>
              {expanded ? "View less" : `View ${hidden} more`}
            </MoreButton>
          )}
        </>
      )}
    </Section>
  );
};

export default RecordSection;
