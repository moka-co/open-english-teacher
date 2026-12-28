import type { ReactNode } from "react";

interface StrokeIconProps {
  className: string;
  dataIcon?: string;
  children: ReactNode;
}

export function StrokeIcon({ className, dataIcon, children }: StrokeIconProps) {
  return (
    <svg
      aria-hidden="true"
      data-icon={dataIcon}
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
    <StrokeIcon className={className} dataIcon="play">
      <polygon points="6 4 20 12 6 20 6 4" />
    </StrokeIcon>
  );
}

export function StopIcon() {
  return (
    <StrokeIcon className="h-3.5 w-3.5" dataIcon="stop">
      <rect x="6" y="6" width="12" height="12" rx="2" />
    </StrokeIcon>
  );
}

export function SpinnerIcon({ className = "h-3.5 w-3.5" }) {
  return (
    <svg
      aria-hidden="true"
      data-icon="spinner"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.5"
      strokeLinecap="round"
      className={`animate-spin ${className}`}
    >
      <circle cx="12" cy="12" r="9" className="opacity-25" />
      <path d="M21 12a9 9 0 0 0-9-9" />
    </svg>
  );
}
