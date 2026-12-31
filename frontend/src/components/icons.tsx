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

/** "settings" from Lucide (ISC licence, see THIRD_PARTY_NOTICES.md). */
export function SettingsIcon({ className = "h-4 w-4 shrink-0" }) {
  return (
    <StrokeIcon className={className} dataIcon="settings">
      <path d="M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915" />
      <circle cx="12" cy="12" r="3" />
    </StrokeIcon>
  );
}

/** The Union Jack, in the real colours and 2:1 proportions of the flag. */
export function UnionJack({ className = "h-10 w-20" }) {
  return (
    <svg role="img" aria-label="British English" viewBox="0 0 60 30" className={className}>
      <clipPath id="union-jack-red-diagonals">
        <path d="M30 15h30v15zv15H0zH0V0zV0h30z" />
      </clipPath>
      <path d="M0 0h60v30H0z" fill="#012169" />
      <path d="M0 0l60 30M60 0L0 30" stroke="#fff" strokeWidth="6" />
      <path
        d="M0 0l60 30M60 0L0 30"
        clipPath="url(#union-jack-red-diagonals)"
        stroke="#c8102e"
        strokeWidth="4"
      />
      <path d="M30 0v30M0 15h60" stroke="#fff" strokeWidth="10" />
      <path d="M30 0v30M0 15h60" stroke="#c8102e" strokeWidth="6" />
    </svg>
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
