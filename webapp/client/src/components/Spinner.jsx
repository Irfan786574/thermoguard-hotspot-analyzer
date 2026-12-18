export default function Spinner({ label = "Loading...", size = "md" }) {
  const dim = size === "sm" ? "h-4 w-4 border-2" : size === "lg" ? "h-10 w-10 border-4" : "h-7 w-7 border-[0.1875rem]";
  return (
    <div className="flex flex-col items-center justify-center gap-3 text-slate-500 dark:text-slate-400">
      <div
        className={`${dim} animate-spin rounded-full border-orange-500/30 border-t-orange-500`}
        aria-hidden="true"
      />
      {label && <span className="text-sm font-medium">{label}</span>}
    </div>
  );
}
