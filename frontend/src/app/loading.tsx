export default function Loading() {
  return (
    <div role="status" className="mx-auto grid w-full max-w-4xl gap-5 p-6">
      <span>Loading…</span>
      {[1, 2, 3].map((i) => (
        <div key={i} aria-hidden className="h-14 animate-pulse rounded-md bg-sunken" />
      ))}
    </div>
  );
}
