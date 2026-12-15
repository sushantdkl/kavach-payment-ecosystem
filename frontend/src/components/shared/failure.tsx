"use client";

/** Shown when a page could not be loaded. The details stay in the log of the server. */
export function Failure() {
  return (
    <div className="grid min-h-[60dvh] place-items-center px-6">
      <div className="max-w-[400px]">
        <h1 className="mb-3">This page did not load</h1>
        <p className="mb-6 text-muted">The service behind it is not answering. Nothing was changed. Try again shortly.</p>
        <button onClick={() => window.location.reload()} className="h-12 cursor-pointer rounded-md bg-ink px-6 font-semibold text-onink">
          Try again
        </button>
      </div>
    </div>
  );
}
