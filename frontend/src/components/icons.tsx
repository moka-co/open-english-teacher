import type { ReactNode } from "react";

interface StrokeIconProps {
  className: string;
  children: ReactNode;
}

export function StrokeIcon({ className, children }: StrokeIconProps) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      {children}
    </svg>
  );
}

export function PlayIcon({ className = "h-3.5 w-3.5" }) {
  return (
    <StrokeIcon className={className}>
      <polygon points="6 4 20 12 6 20 6 4" />
    </StrokeIcon>
  );
}

export function StopIcon() {
  return (
    <StrokeIcon className="h-3.5 w-3.5">
      <rect x="6" y="6" width="12" height="12" rx="2" />
    </StrokeIcon>
  );
}
