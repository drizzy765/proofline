export function Mark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden="true" className={className} focusable="false">
      <path d="M3 21H29" stroke="currentColor" strokeWidth={3} />
      <rect x="11" y="10" width="10" height="9.5" fill="currentColor" />
    </svg>
  );
}
