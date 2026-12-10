type BadgeVariant = 'blue' | 'emerald' | 'orange' | 'slate' | 'rose';

interface StatusBadgeProps {
  label: string;
  variant?: BadgeVariant;
}

const variantStyles: Record<BadgeVariant, string> = {
  blue: 'border-blue-500/30 bg-blue-500/15 text-blue-300',
  emerald: 'border-emerald-500/30 bg-emerald-500/15 text-emerald-300',
  orange: 'border-orange-500/30 bg-orange-500/15 text-orange-300',
  slate: 'border-slate-600/40 bg-slate-800/70 text-slate-300',
  rose: 'border-rose-500/30 bg-rose-500/15 text-rose-300',
};

export function StatusBadge({ label, variant = 'slate' }: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${variantStyles[variant]}`}
    >
      {label}
    </span>
  );
}
