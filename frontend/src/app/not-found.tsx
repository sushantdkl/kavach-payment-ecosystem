import { ButtonLink } from "@/components/ui/button";

export default function NotFound() {
  return (
    <main className="grid min-h-dvh place-items-center px-6">
      <div className="max-w-[400px]">
        <h1 className="mb-3">There is nothing here</h1>
        <p className="mb-6 text-muted">The address may be wrong, or your account cannot open this page.</p>
        <ButtonLink href="/customer">Go to your account</ButtonLink>
      </div>
    </main>
  );
}
