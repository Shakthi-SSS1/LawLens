import { AlertCircle } from 'lucide-react';

interface ErrorAlertProps {
  title?: string;
  message: string;
}

export function ErrorAlert({
  title = 'Request Failed',
  message,
}: ErrorAlertProps) {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-rose-500/35 bg-rose-500/10 px-4 py-3.5 text-xs text-rose-200">
      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
      <div>
        <p className="font-semibold text-rose-300">{title}</p>
        <p className="mt-0.5 leading-relaxed text-rose-200/90">{message}</p>
      </div>
    </div>
  );
}
