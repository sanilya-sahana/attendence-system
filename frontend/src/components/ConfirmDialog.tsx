import { useEffect, useRef, type ReactNode } from "react";

/** Confirmation for deleting a session or removing an entry or a person. */
export function ConfirmDialog({ open, heading, children, confirmLabel, onConfirm, onCancel, busy }: {
  open: boolean; heading: string; children: ReactNode; confirmLabel: string;
  onConfirm: () => void; onCancel: () => void; busy?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);
  return (
    <dialog ref={ref} aria-labelledby="confirm-heading" onCancel={(e) => { e.preventDefault(); onCancel(); }}>
      <h2 id="confirm-heading" className="section-title" style={{ marginTop: 0 }}>{heading}</h2>
      <div>{children}</div>
      <div className="dialog-actions">
        <button type="button" className="btn btn-on-card" onClick={onCancel} autoFocus>Cancel</button>
        <button type="button" className="btn btn-danger" onClick={onConfirm} disabled={busy}>{confirmLabel}</button>
      </div>
    </dialog>
  );
}
