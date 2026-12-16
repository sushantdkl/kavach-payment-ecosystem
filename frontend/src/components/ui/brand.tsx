export function Brand() {
  return (
    <span className="flex items-center gap-2.5 text-lg font-semibold tracking-tight whitespace-nowrap">
      <svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true">
        <rect width="32" height="32" rx="10" fill="var(--color-ink)" />
        <path
          d="M11.5 9v14M21 9l-7.5 7L21 23"
          fill="none"
          stroke="var(--color-lime)"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      Kavach Pay
    </span>
  );
}
