import {
  ArrowRight,
  BookOpenCheck,
  Clock,
  FileCheck2,
  GitCompareArrows,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { BrandLogo } from '../components/BrandLogo';

const features = [
  {
    icon: BookOpenCheck,
    title: 'Plain-Language Translation',
    description:
      'Convert dense statutes, municipal notices, and procurement terms into structured, readable summaries.',
  },
  {
    icon: Clock,
    title: 'Deadlines & Required Actions',
    description:
      'Surface filing cutoffs, affected stakeholders, and concrete next steps before critical windows close.',
  },
  {
    icon: GitCompareArrows,
    title: 'Version Clause Comparison',
    description:
      'Compare old and new PDF revisions side by side to spot added, removed, and modified obligations.',
  },
  {
    icon: ShieldCheck,
    title: 'Local-First Privacy Architecture',
    description:
      'Designed for FastAPI, PyMuPDF, and local Ollama (Qwen2.5:7b) inference with explicit source citations.',
  },
];

const steps = [
  {
    step: '01',
    title: 'Upload Official PDF',
    description:
      'Drag and drop a government directive, regulation, or legal contract into the secure workspace.',
  },
  {
    step: '02',
    title: 'Structured Extraction',
    description:
      'PyMuPDF extracts clean page-referenced text while local AI maps parties, deadlines, and obligations.',
  },
  {
    step: '03',
    title: 'Review & Compare',
    description:
      'Inspect plain-language insights alongside exact source citations or diff against an earlier version.',
  },
];

export function LandingPage() {
  return (
    <div className="min-h-screen bg-[#070D19] text-slate-100">
      {/* Top Navigation */}
      <header className="border-b border-slate-800/80 bg-[#070D19]/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <BrandLogo />
          <div className="flex items-center gap-6">
            <a
              href="#features"
              className="hidden text-sm font-medium text-slate-300 hover:text-white sm:inline"
            >
              Features
            </a>
            <a
              href="#how-it-works"
              className="hidden text-sm font-medium text-slate-300 hover:text-white sm:inline"
            >
              How It Works
            </a>
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white shadow-sm transition hover:bg-blue-500"
            >
              <span>Get Started</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-slate-800/80">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top_right,_rgba(37,99,235,0.18),_transparent_55%),radial-gradient(ellipse_at_bottom_left,_rgba(249,115,22,0.10),_transparent_50%)]" />
        <div className="relative mx-auto max-w-6xl px-6 py-20 sm:py-28">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-blue-500/30 bg-blue-500/10 px-3.5 py-1 text-xs font-medium text-blue-300">
              <Sparkles className="h-3.5 w-3.5 text-orange-400" />
              <span>AI-Powered Legal &amp; Government Document Intelligence</span>
            </div>

            <h1 className="mt-6 text-4xl font-bold tracking-tight text-white sm:text-5xl lg:text-6xl">
              Understand complex legal &amp; policy PDFs in{' '}
              <span className="text-blue-400">plain language</span>.
            </h1>

            <p className="mt-6 max-w-2xl text-base leading-relaxed text-slate-300 sm:text-lg">
              LawLens AI helps compliance teams, small businesses, and citizens
              decode government notices, regulations, and contracts—highlighting
              affected parties, deadlines, required actions, and clause changes
              with verifiable source references.
            </p>

            <div className="mt-9 flex flex-wrap items-center gap-4">
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-6 py-3.5 text-sm font-semibold text-white shadow-lg shadow-blue-950/60 transition hover:bg-blue-500"
              >
                <span>Get Started</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/analyze"
                className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-[#0B1324] px-6 py-3.5 text-sm font-semibold text-slate-200 transition hover:border-orange-500/50 hover:text-white"
              >
                <FileCheck2 className="h-4 w-4 text-orange-400" />
                <span>Analyze a Document</span>
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section id="features" className="mx-auto max-w-6xl px-6 py-20">
        <div className="max-w-2xl">
          <p className="text-xs font-semibold uppercase tracking-widest text-orange-400">
            Capabilities
          </p>
          <h2 className="mt-2 text-2xl font-bold tracking-tight text-white sm:text-3xl">
            Built for clarity, traceability, and speed
          </h2>
          <p className="mt-3 text-sm text-slate-400">
            Every summary is structured for decision-makers and anchored back to
            the exact page and section of the original document.
          </p>
        </div>

        <div className="mt-10 grid gap-6 sm:grid-cols-2">
          {features.map((feature) => {
            const Icon = feature.icon;
            return (
              <div
                key={feature.title}
                className="rounded-2xl border border-slate-800 bg-[#0B1324] p-6 transition hover:border-blue-500/40"
              >
                <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-blue-500/15 text-blue-400 ring-1 ring-blue-500/25">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="mt-4 text-base font-semibold text-white">
                  {feature.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-400">
                  {feature.description}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      {/* How It Works Section */}
      <section
        id="how-it-works"
        className="border-t border-slate-800/80 bg-[#0B1324]/60"
      >
        <div className="mx-auto max-w-6xl px-6 py-20">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-widest text-blue-400">
              Workflow
            </p>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-white sm:text-3xl">
              How LawLens AI works
            </h2>
          </div>

          <div className="mt-10 grid gap-6 md:grid-cols-3">
            {steps.map((item) => (
              <div
                key={item.step}
                className="rounded-2xl border border-slate-800 bg-[#070D19] p-6"
              >
                <span className="text-xs font-bold tracking-widest text-orange-400">
                  STEP {item.step}
                </span>
                <h3 className="mt-3 text-base font-semibold text-white">
                  {item.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-400">
                  {item.description}
                </p>
              </div>
            ))}
          </div>

          <div className="mt-12 flex flex-col items-start justify-between gap-4 rounded-2xl border border-blue-500/25 bg-gradient-to-r from-[#0F192E] to-[#0B1324] p-8 sm:flex-row sm:items-center">
            <div>
              <h3 className="text-lg font-semibold text-white">
                Ready to inspect a legal or government document?
              </h3>
              <p className="mt-1 text-sm text-slate-400">
                Open the workspace dashboard to explore sample analyses, upload PDFs, or compare versions.
              </p>
            </div>
            <Link
              to="/dashboard"
              className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-orange-500 px-5 py-3 text-sm font-semibold text-white transition hover:bg-orange-400"
            >
              <span>Get Started</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </section>

      <footer className="border-t border-slate-800/80 py-6 text-center text-xs text-slate-500">
        LawLens AI — Informational document simplification platform. Not a substitute for licensed legal counsel.
      </footer>
    </div>
  );
}
