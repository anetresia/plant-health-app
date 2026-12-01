import { useEffect, useId, useRef } from "react";
import { Icon } from "./Design";

export default function Modal({
  title, children, onClose, panel = false, busy = false, titleIcon,
  description, className = "", onAnimationEnd, onNativeClose, showClose = true,
}) {
  const titleId = useId();
  const descriptionId = useId();
  const dialog = useRef(null);
  useEffect(() => {
    const element = dialog.current;
    const trigger = document.activeElement;
    element.showModal();
    element.querySelector("[data-dialog-initial-focus]")?.focus();
    return () => {
      element.close();
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus();
    };
  }, []);
  return (
    <dialog ref={dialog} className={`dialog ${panel ? "side-panel" : ""} ${className}`}
      aria-labelledby={titleId} aria-describedby={description ? descriptionId : undefined}
      onAnimationEnd={onAnimationEnd}
      onClose={(event) => {
        if (event.currentTarget.isConnected && !event.currentTarget.open) onNativeClose?.();
      }}
      onCancel={(event) => { event.preventDefault(); if (!busy) onClose(); }}
      onClick={(event) => { if (!busy && event.target === event.currentTarget) onClose(); }}>
      <div className="dialog-inner">
        <header className="dialog-header">
          <div className="dialog-heading">
            {titleIcon && <span className="feature-icon"><Icon name={titleIcon} /></span>}
            <h2 id={titleId}>{title}</h2>
          </div>
          {showClose && <button className="icon-btn" type="button" aria-label="Close dialog" onClick={onClose} disabled={busy}><Icon name="close" /></button>}
        </header>
        {description && <p id={descriptionId} className="dialog-description">{description}</p>}
        {children}
      </div>
    </dialog>
  );
}
