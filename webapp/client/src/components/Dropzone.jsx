import { useRef, useState } from "react";
import { ImagePlus, X } from "lucide-react";

export default function Dropzone({
  label,
  hint,
  file,
  previewUrl,
  onSelect,
  onClear,
  required = false,
}) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);

  const handleFiles = (files) => {
    const picked = files?.[0];
    if (picked) onSelect(picked);
  };

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <label className="text-sm font-semibold text-slate-800 dark:text-slate-200">
          {label}
          {required && <span className="ml-1 text-orange-500">*</span>}
        </label>
        {file && (
          <button
            type="button"
            onClick={onClear}
            className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-red-600 dark:text-slate-400 dark:hover:text-red-400"
          >
            <X className="h-3.5 w-3.5" /> Remove
          </button>
        )}
      </div>

      <div
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handleFiles(e.dataTransfer.files);
        }}
        className={`group relative flex min-h-52 cursor-pointer flex-col items-center justify-center overflow-hidden rounded-2xl border-2 border-dashed p-5 text-center transition ${
          dragging
            ? "border-orange-500 bg-orange-50/70 dark:bg-orange-950/30"
            : file
            ? "border-slate-300 bg-slate-50 dark:border-slate-700 dark:bg-slate-900/80"
            : "border-slate-300 bg-white hover:border-orange-400 hover:bg-orange-50/30 dark:border-slate-700 dark:bg-slate-900 dark:hover:border-orange-500/70 dark:hover:bg-slate-900/60"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept="image/*,.jpg,.jpeg,.png,.bmp,.tif,.tiff,.webp"
          className="hidden"
          onChange={(e) => {
            handleFiles(e.target.files);
            e.target.value = "";
          }}
        />

        {previewUrl ? (
          <div className="flex w-full flex-col items-center gap-3">
            <img
              src={previewUrl}
              alt={file?.name || "Selected preview"}
              className="max-h-44 rounded-xl object-contain shadow-sm"
            />
            <div className="text-xs text-slate-600 dark:text-slate-300">
              <span className="font-semibold">{file?.name}</span>{" "}
              <span className="text-slate-400">
                ({((file?.size || 0) / 1024).toFixed(0)} KB)
              </span>
            </div>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-2.5">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-orange-100 text-orange-600 transition group-hover:scale-105 dark:bg-orange-950/70 dark:text-orange-400">
              <ImagePlus className="h-6 w-6" />
            </div>
            <div>
              <p className="text-sm font-semibold text-slate-800 dark:text-slate-100">
                Drop image here or <span className="text-orange-600 dark:text-orange-400">browse</span>
              </p>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{hint}</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
