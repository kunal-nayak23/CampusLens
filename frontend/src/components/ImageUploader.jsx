import { useEffect, useId, useRef, useState } from "react";
import Icon from "./Icons.jsx";
import { useAppInfo } from "../hooks/useAppInfo.jsx";

const EXT_NAMES = { "image/jpeg": "JPG", "image/png": "PNG", "image/webp": "WebP" };
const formatSize = (b) => (b >= 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);
const makeId = () => `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;

/**
 * Controlled image picker. `files` is an array of { id, file, previewUrl, label }.
 * Validates type, size and count on the client; the backend re-validates everything.
 *   multiple      allow several images (default false)
 *   labelOptions  optional [{value,label}] -> shows a label dropdown per image
 */
export default function ImageUploader({
  files,
  onChange,
  multiple = false,
  maxFiles,
  labelOptions,
  disabled = false,
  hint,
}) {
  const { limits } = useAppInfo();
  const inputId = useId();
  const inputRef = useRef(null);
  const [errors, setErrors] = useState([]);
  const [dragging, setDragging] = useState(false);
  const prevUrls = useRef(new Set());

  const countLimit = multiple ? Math.min(maxFiles || limits.max_files_per_request, limits.max_files_per_request) : 1;
  const maxBytes = limits.max_upload_mb * 1024 * 1024;
  const accepted = limits.allowed_mime_types;
  const typeText = accepted.map((t) => EXT_NAMES[t] || t).join(", ");

  // Release object URLs for previews that were removed or cleared by the parent.
  useEffect(() => {
    const current = new Set(files.map((f) => f.previewUrl));
    prevUrls.current.forEach((url) => !current.has(url) && URL.revokeObjectURL(url));
    prevUrls.current = current;
  }, [files]);
  useEffect(() => () => prevUrls.current.forEach((u) => URL.revokeObjectURL(u)), []);

  function addFiles(fileList) {
    const incoming = Array.from(fileList || []);
    if (!incoming.length) return;
    const problems = [];
    const next = multiple ? [...files] : [];

    for (const file of incoming) {
      if (!accepted.includes(file.type)) {
        problems.push(`"${file.name}" is not a supported image. Use ${typeText}.`);
      } else if (file.size > maxBytes) {
        problems.push(`"${file.name}" is ${formatSize(file.size)}; the limit is ${limits.max_upload_mb} MB.`);
      } else if (file.size === 0) {
        problems.push(`"${file.name}" is empty.`);
      } else if (next.some((f) => f.file.name === file.name && f.file.size === file.size)) {
        problems.push(`"${file.name}" is already added.`);
      } else if (next.length >= countLimit) {
        problems.push(`You can add at most ${countLimit} image${countLimit === 1 ? "" : "s"}.`);
        break;
      } else {
        next.push({
          id: makeId(),
          file,
          previewUrl: URL.createObjectURL(file),
          label: labelOptions ? labelOptions[0].value : "",
        });
      }
    }
    setErrors(problems);
    onChange(next);
  }

  const remove = (id) => {
    setErrors([]);
    onChange(files.filter((f) => f.id !== id));
  };
  const setLabel = (id, label) => onChange(files.map((f) => (f.id === id ? { ...f, label } : f)));

  const full = files.length >= countLimit;
  const openPicker = () => !disabled && inputRef.current?.click();

  return (
    <div className="uploader">
      {!(full && !multiple) && (
        <div
          className={`dropzone${dragging ? " is-dragging" : ""}${disabled ? " is-disabled" : ""}`}
          role="button"
          tabIndex={disabled ? -1 : 0}
          aria-disabled={disabled}
          aria-describedby={`${inputId}-hint`}
          onClick={openPicker}
          onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), openPicker())}
          onDragOver={(e) => { e.preventDefault(); !disabled && setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => { e.preventDefault(); setDragging(false); !disabled && addFiles(e.dataTransfer.files); }}
        >
          <Icon name="upload" size={30} />
          <p className="dropzone-title">
            <span className="link-like">Choose {multiple ? "images" : "an image"}</span> or drag and drop
          </p>
          <p id={`${inputId}-hint`} className="muted small">
            {hint || `${typeText} · up to ${limits.max_upload_mb} MB each`}
            {multiple && ` · ${files.length}/${countLimit} added`}
          </p>
          <input
            ref={inputRef}
            id={inputId}
            type="file"
            hidden
            multiple={multiple}
            accept={accepted.join(",")}
            disabled={disabled}
            onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }}
          />
        </div>
      )}

      {errors.length > 0 && (
        <ul className="field-errors" role="alert">
          {errors.map((m) => <li key={m}>{m}</li>)}
        </ul>
      )}

      {files.length > 0 && (
        <ul className={`previews${multiple ? " previews-grid" : ""}`} aria-label="Selected images">
          {files.map((item, i) => (
            <li key={item.id} className="preview">
              <img src={item.previewUrl} alt={`Preview of ${item.file.name}`} />
              <div className="preview-meta">
                <span className="preview-name" title={item.file.name}>{item.file.name}</span>
                <span className="muted small">{formatSize(item.file.size)}</span>
                {labelOptions && (
                  <select
                    aria-label={`Role of image ${i + 1}`}
                    value={item.label}
                    disabled={disabled}
                    onChange={(e) => setLabel(item.id, e.target.value)}
                  >
                    {labelOptions.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                  </select>
                )}
              </div>
              <button
                type="button"
                className="icon-btn danger"
                onClick={() => remove(item.id)}
                disabled={disabled}
                aria-label={`Remove ${item.file.name}`}
              >
                <Icon name="trash" size={18} />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
