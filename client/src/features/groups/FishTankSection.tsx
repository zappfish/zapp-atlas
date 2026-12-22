import { useCallback, useState } from "react";
import type { FishTankEntry } from "@/api/types";
import { useDeleteFish } from "@/api/hooks";
import ConfirmDialog from "@/components/ConfirmDialog";
import { EyeIcon, TrashIcon } from "@/components/icons";
import { describeFish, zfinStatus } from "@/fish";
import AddFishForm from "./AddFishForm";
import RecordSection, { type Row } from "@/components/RecordSection";
import { RowIconButton, RowIconLink } from "@/styles/elements";

const toRows = (groupId: number, entries: FishTankEntry[]): Row[] =>
  entries.map((entry) => ({
    id: entry.id,
    label: entry.nickname ?? describeFish(entry.fish),
    sublabel: zfinStatus(entry.fish),
    href: `/research-groups/${groupId}/fish-tank/${entry.id}`,
  }));

const RowActions = ({
  row,
  onRemove,
}: {
  row: Row;
  onRemove: (row: Row) => void;
}) => {
  const remove = useCallback(() => onRemove(row), [onRemove, row]);

  return (
    <>
      <RowIconLink
        to={row.href ?? ""}
        aria-label={`View details for ${row.label}`}
        title="View details"
      >
        <EyeIcon />
      </RowIconLink>
      <RowIconButton isDanger onClick={remove} aria-label={`Remove ${row.label}`} title="Remove">
        <TrashIcon />
      </RowIconButton>
    </>
  );
};

const FishTankSection = ({
  groupId,
  entries,
  isPending,
  error,
  onRetry,
}: {
  groupId: number;
  entries: FishTankEntry[];
  isPending: boolean;
  error: Error | null;
  onRetry: () => void;
}) => {
  const [adding, setAdding] = useState(false);
  const [removing, setRemoving] = useState<Row | null>(null);
  const deleteFish = useDeleteFish(groupId);

  const confirmRemove = () => {
    if (!removing) return;
    deleteFish.mutate(removing.id, { onSuccess: () => setRemoving(null) });
  };

  return (
    <>
      <RecordSection
        id="fish-tank"
        title="Fish Tank"
        rows={toRows(groupId, entries)}
        isPending={isPending}
        error={error}
        onRetry={onRetry}
        emptyText="Add a fish line to start building this group's tank."
        actions={
          <button
            className="btn btn--secondary"
            type="button"
            onClick={() => setAdding(true)}
          >
            + Add fish
          </button>
        }
        rowActions={(row) => (
          <RowActions row={row} onRemove={setRemoving} />
        )}
      />

      <AddFishForm
        groupId={groupId}
        open={adding}
        onClose={() => setAdding(false)}
      />

      <ConfirmDialog
        open={removing !== null}
        title="Remove fish line"
        message={`Remove ${removing?.label ?? ""} from this group's tank?`}
        isPending={deleteFish.isPending}
        error={deleteFish.error?.message}
        onConfirm={confirmRemove}
        onClose={() => {
          deleteFish.reset();
          setRemoving(null);
        }}
      />
    </>
  );
};

export default FishTankSection;
