import { Link } from "react-router-dom";

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 px-4 text-center dark:bg-slate-950">
      <p className="text-sm font-semibold uppercase tracking-wider text-orange-600 dark:text-orange-400">
        404
      </p>
      <h1 className="mt-2 text-3xl font-bold text-slate-900 dark:text-white">Page not found</h1>
      <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
        The page you requested does not exist.
      </p>
      <Link
        to="/dashboard"
        className="mt-6 rounded-xl bg-gradient-to-r from-orange-500 to-red-600 px-5 py-2.5 text-sm font-semibold text-white"
      >
        Return to Dashboard
      </Link>
    </div>
  );
}
