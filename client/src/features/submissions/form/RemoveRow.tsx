import { useState } from "react";
import ConfirmDialog from "@/components/ConfirmDialog";
import Modal from "@/components/Modal";
import {
  EntryRemove,
  ModalActions,
  ModalPanel,
  ModalText,
  ModalTitle,
} from "@/styles/elements";

/**
 * A card's Remove button. A row that was never saved goes at once. One that
 * was is asked about first, and is gone from the server once the experiment
 * is saved.
 */
const RemoveRow = ({
  name,
  contents,
  isSaved,
  reasonNot,
  onRemove,
}: {
  /** What the card is called, e.g. "Observation 2". */
  name: string;
  /** What goes with it, e.g. "its exposure events and observations". */
  contents?: string;
  isSaved: boolean;
  /** Why it cannot be removed as things stand. Asked when the button is pressed. */
  reasonNot?: () => string | null;
  onRemove: () => void;
}) => {
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState<string | null>(null);
  const title = `Remove ${name.toLowerCase()}`;

  const start = () => {
    const found = reasonNot?.() ?? null;
    if (found) setReason(found);
    else if (isSaved) setAsking(true);
    else onRemove();
  };

  return (
    <>
      <EntryRemove type="button" aria-label={title} onClick={start}>
        Remove
      </EntryRemove>

      <ConfirmDialog
        open={asking}
        title={title}
        message={`Remove ${name.toLowerCase()}${contents ? `, with ${contents}` : ""}? It is deleted when you save the experiment.`}
        onConfirm={onRemove}
        onClose={() => setAsking(false)}
      />

      <Modal open={reason !== null} title={title} onClose={() => setReason(null)}>
        <ModalPanel>
          <ModalTitle>{title}</ModalTitle>
          <ModalText>{reason}</ModalText>
          <ModalActions>
            <button
              className="btn btn--neutral"
              type="button"
              onClick={() => setReason(null)}
            >
              Close
            </button>
          </ModalActions>
        </ModalPanel>
      </Modal>
    </>
  );
};

export default RemoveRow;
