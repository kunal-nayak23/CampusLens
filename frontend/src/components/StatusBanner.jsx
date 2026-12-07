import Icon from "./Icons.jsx";

const ICONS = { success: "check", error: "alert", info: "info" };

/** kind: success | error | info. Errors are announced immediately to screen readers. */
export default function StatusBanner({ kind = "info", title, children, onDismiss }) {
  return (
    <div className={`banner banner-${kind}`} role={kind === "error" ? "alert" : "status"}>
      <Icon name={ICONS[kind]} />
      <div className="banner-body">
        {title && <strong>{title}</strong>}
        {children && <div>{children}</div>}
      </div>
      {onDismiss && (
        <button type="button" className="icon-btn" onClick={onDismiss} aria-label="Dismiss message">
          <Icon name="close" size={16} />
        </button>
      )}
    </div>
  );
}
