import { Link } from "react-router-dom";
import { ArrowRight, Cpu, Flame, ShieldCheck, Thermometer, UploadCloud } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import ThemeToggle from "../components/ThemeToggle";

const FEATURES = [
  {
    icon: Thermometer,
    title: "Radiometric FLIR & Fallback",
    desc: "Extracts exact pixel temperatures from FLIR JPGs via exiftool/flyr, with colour-palette estimation for PNGs and standard images.",
  },
  {
    icon: Cpu,
    title: "Dual AI Verdict",
    desc: "Runs both your trained Random Forest (13 geometric/thermal features) and fine-tuned ResNet18 CNN on every detected hotspot.",
  },
  {
    icon: ShieldCheck,
    title: "Interactive Inspection & Reports",
    desc: "Explore live pixel temperatures, switch colormaps, inspect 112px ResNet crops, and export PDF or CSV audit reports.",
  },
];

export default function Landing() {
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-orange-500 to-red-600 text-white shadow-md shadow-orange-500/25">
            <Flame className="h-5 w-5" />
          </div>
          <span className="text-lg font-bold tracking-tight">ThermoGuard</span>
        </div>

        <div className="flex items-center gap-3">
          <ThemeToggle />
          {user ? (
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-orange-500 to-red-600 px-4 py-2 text-sm font-semibold text-white shadow-sm shadow-orange-500/25 transition hover:opacity-95"
            >
              Go to Dashboard <ArrowRight className="h-4 w-4" />
            </Link>
          ) : (
            <>
              <Link
                to="/login"
                className="rounded-xl px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-200/70 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                Log in
              </Link>
              <Link
                to="/signup"
                className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-orange-500 to-red-600 px-4 py-2 text-sm font-semibold text-white shadow-sm shadow-orange-500/25 transition hover:opacity-95"
              >
                Get Started <ArrowRight className="h-4 w-4" />
              </Link>
            </>
          )}
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 pt-12 pb-20">
        <div className="mx-auto max-w-3xl text-center">
          <span className="inline-flex items-center gap-2 rounded-full border border-orange-200 bg-orange-50 px-3.5 py-1 text-xs font-semibold text-orange-700 dark:border-orange-900/70 dark:bg-orange-950/60 dark:text-orange-300">
            <UploadCloud className="h-3.5 w-3.5" /> Substation Thermal Fault Diagnostics
          </span>
          <h1 className="mt-6 text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl dark:text-white">
            Detect Electrical Hotspots with{" "}
            <span className="bg-gradient-to-r from-orange-500 to-red-600 bg-clip-text text-transparent">
              Random Forest & ResNet18
            </span>
          </h1>
          <p className="mt-5 text-base leading-relaxed text-slate-600 sm:text-lg dark:text-slate-300">
            Upload radiometric FLIR thermal captures or standard thermal images from your computer.
            Compare classical 13-feature classification against deep transfer learning side-by-side.
          </p>

          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link
              to={user ? "/analyze" : "/signup"}
              className="inline-flex items-center gap-2 rounded-2xl bg-gradient-to-r from-orange-500 to-red-600 px-6 py-3.5 text-sm font-semibold text-white shadow-lg shadow-orange-500/25 transition hover:translate-y-[-1px]"
            >
              {user ? "Analyze a Thermal Image" : "Create Free Account"}
              <ArrowRight className="h-4 w-4" />
            </Link>
            {!user && (
              <Link
                to="/login"
                className="rounded-2xl border border-slate-300 bg-white px-6 py-3.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                Sign In
              </Link>
            )}
          </div>
        </div>

        <div className="mt-16 grid gap-6 md:grid-cols-3">
          {FEATURES.map(({ icon: Icon, title, desc }) => (
            <div
              key={title}
              className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs transition hover:border-orange-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-orange-800"
            >
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-orange-100 text-orange-600 dark:bg-orange-950/70 dark:text-orange-400">
                <Icon className="h-5 w-5" />
              </div>
              <h2 className="mt-4 text-base font-bold text-slate-900 dark:text-white">{title}</h2>
              <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-400">{desc}</p>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
