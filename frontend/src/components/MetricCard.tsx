import type { LucideIcon } from 'lucide-react';

interface MetricCardProps {
  title: string;
  value: string | number;
  subtitle: string;
  icon: LucideIcon;
  accent?: 'blue' | 'orange';
}

export function MetricCard({
  title,
  value,
  subtitle,
  icon: Icon,
  accent = 'blue',
}: MetricCardProps) {
  const iconStyle =
    accent === 'orange'
      ? 'bg-orange-500/15 text-orange-400 ring-orange-500/25'
      : 'bg-blue-500/15 text-blue-400 ring-blue-500/25';

  return (
    <div className="rounded-xl border border-slate-800 bg-[#0B1324] p-5 transition-colors hover:border-slate-700">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
            {title}
          </p>
          <p className="mt-2 text-2xl font-semibold tracking-tight text-white">
            {value}
          </p>
          <p className="mt-1 text-xs text-slate-400">{subtitle}</p>
        </div>
        <div className={`rounded-lg p-2.5 ring-1 ${iconStyle}`}>
          <Icon className="h-5 w-5" />
        </div>
      </div>
    </div>
  );
}
