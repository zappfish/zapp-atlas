import { useCallback, useState } from "react";
import { useNavigate } from "react-router";
import type { FishTankEntry } from "@/api/types";
import { useDeleteFish } from "@/api/hooks";
import ConfirmDialog from "@/components/ConfirmDialog";
import RowMenu, { RowMenuItem } from "@/components/RowMenu";
import { EyeIcon, TrashIcon } from "@/components/icons";
import { describeFish, zfinStatus } from "@/fish";
import AddFishForm from "./AddFishForm";
import RecordSection, { type Row } from "@/components/RecordSection";

const toRows = (groupId: number, entries: FishTankEntry[]): Row[] =>
  entries.map((entry) => ({
    id: entry.id,
    label: entry.nickname ?? describeFish(entry.fish),
    sublabel: zfinStatus(entry.fish),
    href: `/research-groups/${groupId}/fish-tank/${entry.id}`,
  }));

const RowActions = ({
  row,
  groupId,
  onRemove,
}: {
  row: Row;
  groupId: number;
  onRemove: (row: Row) => void;
}) => {
  const navigate = useNavigate();

  const view = useCallback(
    () => navigate(`/research-groups/${groupId}/fish-tank/${row.id}`),
    [navigate, groupId, row.id],
  );
  const remove = useCallback(() => onRemove(row), [onRemove, row]);

  return (
    <RowMenu label={`Actions for ${row.label}`}>
      <RowMenuItem icon={<EyeIcon />} label="View details" onClick={view} />
      <RowMenuItem icon={<TrashIcon />} label="Remove" danger onClick={remove} />
    </RowMenu>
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
          <RowActions row={row} groupId={groupId} onRemove={setRemoving} />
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
