import { useCallback, useState } from "react";
import type { CabinetEntry } from "@/api/types";
import { useDeleteChemical } from "@/api/hooks";
import ConfirmDialog from "@/components/ConfirmDialog";
import { EyeIcon, PencilIcon, TrashIcon } from "@/components/icons";
import AddChemicalForm from "./AddChemicalForm";
import EditChemicalForm from "./EditChemicalForm";
import RecordSection, { type Row } from "@/components/RecordSection";
import { RowIconButton, RowIconLink } from "@/styles/elements";

// Only a chemical id for now; a name would become the label and this the sub.
const toRows = (groupId: number, entries: CabinetEntry[]): Row[] =>
  entries.map((entry) => ({
    id: entry.id,
    label: entry.chemical_id,
    sublabel: entry.nickname ?? undefined,
    href: `/research-groups/${groupId}/chemical-cabinet/${entry.id}`,
  }));

const RowActions = ({
  row,
  onEdit,
  onRemove,
}: {
  row: Row;
  onEdit: (row: Row) => void;
  onRemove: (row: Row) => void;
}) => {
  const edit = useCallback(() => onEdit(row), [onEdit, row]);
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
      <RowIconButton onClick={edit} aria-label={`Edit ${row.label}`} title="Edit">
        <PencilIcon />
      </RowIconButton>
      <RowIconButton isDanger onClick={remove} aria-label={`Remove ${row.label}`} title="Remove">
        <TrashIcon />
      </RowIconButton>
    </>
  );
};

const CabinetSection = ({
  groupId,
  entries,
  isPending,
  error,
  onRetry,
}: {
  groupId: number;
  entries: CabinetEntry[];
  isPending: boolean;
  error: Error | null;
  onRetry: () => void;
}) => {
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<Row | null>(null);
  const [removing, setRemoving] = useState<Row | null>(null);
  const deleteChemical = useDeleteChemical(groupId);

  const confirmRemove = () => {
    if (!removing) return;
    deleteChemical.mutate(removing.id, { onSuccess: () => setRemoving(null) });
  };

  return (
    <>
      <RecordSection
        id="chemical-cabinet"
        title="Chemical Cabinet"
        rows={toRows(groupId, entries)}
        isPending={isPending}
        error={error}
        onRetry={onRetry}
        emptyText="Add a chemical to this group's cabinet."
        actions={
          <button
            className="btn btn--secondary"
            type="button"
            onClick={() => setAdding(true)}
          >
            + Add chemical
          </button>
        }
        rowActions={(row) => (
          <RowActions
            row={row}
            onEdit={setEditing}
            onRemove={setRemoving}
          />
        )}
      />

      <AddChemicalForm
        groupId={groupId}
        open={adding}
        onClose={() => setAdding(false)}
      />

      <EditChemicalForm
        groupId={groupId}
        entry={editing}
        onClose={() => setEditing(null)}
      />

      <ConfirmDialog
        open={removing !== null}
        title="Remove chemical"
        message={`Remove ${removing?.label ?? ""} from this group's cabinet?`}
        isPending={deleteChemical.isPending}
        error={deleteChemical.error?.message}
        onConfirm={confirmRemove}
        onClose={() => {
          deleteChemical.reset();
          setRemoving(null);
        }}
      />
    </>
  );
};

export default CabinetSection;
