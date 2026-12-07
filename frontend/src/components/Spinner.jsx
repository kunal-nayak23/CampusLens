export default function Spinner({ label = "Loading", size = 18 }) {
  return (
    <span className="spinner" role="status" aria-label={label} style={{ width: size, height: size }} />
  );
}
