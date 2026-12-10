import { Scale } from 'lucide-react';

interface BrandLogoProps {
  size?: 'sm' | 'md' | 'lg';
}

export function BrandLogo({ size = 'md' }: BrandLogoProps) {
  const iconBox =
    size === 'sm'
      ? 'h-8 w-8 rounded-lg'
      : size === 'lg'
        ? 'h-11 w-11 rounded-xl'
        : 'h-9 w-9 rounded-lg';

  const textSize =
    size === 'sm' ? 'text-base' : size === 'lg' ? 'text-2xl' : 'text-lg';

  return (
    <div className="inline-flex items-center gap-2.5">
      <div
        className={`${iconBox} flex items-center justify-center bg-gradient-to-br from-blue-500 to-blue-700 shadow-lg shadow-blue-950/50 ring-1 ring-blue-400/30`}
      >
        <Scale className="h-4.5 w-4.5 text-white" />
      </div>
      <div className="flex items-baseline gap-1">
        <span className={`${textSize} font-semibold tracking-tight text-white`}>
          LawLens
        </span>
        <span className={`${textSize} font-semibold tracking-tight text-orange-400`}>
          AI
        </span>
      </div>
    </div>
  );
}
