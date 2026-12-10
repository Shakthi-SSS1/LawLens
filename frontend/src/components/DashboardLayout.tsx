import {
  FileSearch,
  GitCompareArrows,
  History,
  Home,
  LayoutDashboard,
  Menu,
  X,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, NavLink, Outlet } from 'react-router-dom';
import { getHealthStatus } from '../services/healthService';
import { BrandLogo } from './BrandLogo';

const navItems = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/analyze', label: 'Analyze Document', icon: FileSearch },
  { to: '/compare', label: 'Compare Documents', icon: GitCompareArrows },
  { to: '/history', label: 'Document History', icon: History },
];

export function DashboardLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [apiConnected, setApiConnected] = useState<boolean | null>(null);

  useEffect(() => {
    let active = true;
    getHealthStatus()
      .then(() => {
        if (active) setApiConnected(true);
      })
      .catch(() => {
        if (active) setApiConnected(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-[#0B1324] border-r border-slate-800/90 px-4 py-6">
      <div className="space-y-8">
        <div className="flex items-center justify-between px-2">
          <Link to="/" onClick={() => setSidebarOpen(false)}>
            <BrandLogo />
          </Link>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="space-y-1.5">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-blue-600/15 text-blue-400 ring-1 ring-blue-500/30'
                      : 'text-slate-400 hover:bg-slate-800/60 hover:text-slate-100'
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>

      <div className="space-y-4">
        <div className="rounded-xl border border-slate-800 bg-[#070D19] p-3.5 text-xs">
          <div className="flex items-center justify-between">
            <span className="font-medium text-slate-300">Backend API</span>
            <span
              className={`inline-flex items-center gap-1.5 font-medium ${
                apiConnected === true
                  ? 'text-emerald-400'
                  : apiConnected === false
                    ? 'text-orange-400'
                    : 'text-slate-400'
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  apiConnected === true
                    ? 'bg-emerald-400'
                    : apiConnected === false
                      ? 'bg-orange-400'
                      : 'bg-slate-500'
                }`}
              />
              {apiConnected === true
                ? 'Online'
                : apiConnected === false
                  ? 'Offline'
                  : 'Checking'}
            </span>
          </div>
          <p className="mt-1.5 text-[11px] text-slate-500">
            Local Ollama LLM runtime
          </p>
        </div>

        <Link
          to="/"
          className="flex items-center gap-2.5 rounded-xl px-3.5 py-2 text-xs font-medium text-slate-400 transition-colors hover:bg-slate-800/60 hover:text-slate-200"
        >
          <Home className="h-4 w-4" />
          <span>Back to Landing Page</span>
        </Link>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#070D19] text-slate-100">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 lg:block">{sidebarContent}</aside>

      {/* Mobile Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/60 backdrop-blur-xs"
            onClick={() => setSidebarOpen(false)}
          />
          <div className="relative z-10 w-64 max-w-[80vw]">{sidebarContent}</div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-800/80 bg-[#0B1324]/80 px-4 py-3 backdrop-blur-md lg:hidden">
          <Link to="/">
            <BrandLogo size="sm" />
          </Link>
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            className="rounded-lg p-2 text-slate-300 hover:bg-slate-800"
            aria-label="Open navigation"
          >
            <Menu className="h-5 w-5" />
          </button>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
