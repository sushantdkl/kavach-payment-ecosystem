"use client";

export default function ErrorPage() {
  return (
    <main className="grid min-h-dvh place-items-center px-6">
      <div className="max-w-[400px]">
        <h1 className="mb-3">This page did not load</h1>
        <p className="mb-6 text-muted">The sign-in service is not answering. Try again shortly.</p>
        <button
          onClick={() => window.location.reload()}
          className="h-12 cursor-pointer rounded-md bg-ink px-6 font-semibold text-onink"
        >
          Try again
        </button>
      </div>
    </main>
  );
}
