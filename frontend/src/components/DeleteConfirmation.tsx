interface DeleteConfirmationProps {
  question: string;
  confirmLabel: string;
  onConfirm: () => void;
  onCancel: () => void;
}

/** Asks before deleting chats, and says what else goes with them. */
export function DeleteConfirmation({
  question,
  confirmLabel,
  onConfirm,
  onCancel,
}: DeleteConfirmationProps) {
  return (
    <div role="group" aria-label={question} className="text-xs text-slate-700">
      <p>
        <span className="font-semibold">{question}</span> This also deletes the practice
        sentences, topic progress and reviews.
      </p>
      <div className="mt-2 flex gap-2">
        <button
          type="button"
          aria-label={confirmLabel}
          onClick={onConfirm}
          className="rounded-md bg-red-600 px-2.5 py-1 font-medium text-white hover:bg-red-700"
        >
          Delete
        </button>
        <button
          type="button"
          autoFocus
          onClick={onCancel}
          className="rounded-md border border-slate-300 bg-white px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-50"
        >
          Cancel
        </button>
      </div>
    </div>
  );
}
