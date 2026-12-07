import Icon from "./Icons.jsx";

export default function PageHeader({ module, children }) {
  return (
    <header className={`page-header accent-${module.accent}`}>
      <span className="page-header-icon" aria-hidden="true">
        <Icon name={module.icon} size={26} />
      </span>
      <div>
        <p className="eyebrow">Module {module.number} · {module.approach}</p>
        <h1>{module.title}</h1>
        <p className="lead">{module.tagline}</p>
        {children}
      </div>
    </header>
  );
}
