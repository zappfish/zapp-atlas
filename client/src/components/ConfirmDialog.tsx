import Modal from "./Modal";
import {
  ModalActions,
  ModalPanel,
  ModalError,
  ModalText,
  ModalTitle,
} from "@/styles/elements";

/** Confirmation before something that matters. A removal, unless told otherwise. */
const ConfirmDialog = ({
  open,
  title,
  message,
  confirmLabel = "Remove",
  pendingLabel = "Removing…",
  danger = true,
  isPending = false,
  isReady = true,
  error,
  onConfirm,
  onClose,
}: {
  open: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  pendingLabel?: string;
  danger?: boolean;
  isPending?: boolean;
  /** Whether there is enough to go on yet, for a dialog that reads it first. */
  isReady?: boolean;
  error?: string;
  onConfirm: () => void;
  onClose: () => void;
}) => (
  <Modal open={open} title={title} onClose={onClose}>
    <ModalPanel>
      <ModalTitle>{title}</ModalTitle>
      <ModalText>{message}</ModalText>

      {error && <ModalError role="alert">{error}</ModalError>}

      <ModalActions>
        <button className="btn btn--neutral" type="button" onClick={onClose}>
          Cancel
        </button>
        <button
          className={danger ? "btn btn--danger" : "btn btn--primary"}
          type="button"
          onClick={onConfirm}
          disabled={isPending || !isReady}
        >
          {isPending ? pendingLabel : confirmLabel}
        </button>
      </ModalActions>
    </ModalPanel>
  </Modal>
);

export default ConfirmDialog;
