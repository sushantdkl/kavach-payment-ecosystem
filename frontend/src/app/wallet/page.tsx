import { currentSession } from "@/lib/session";

export default async function Page() {
  const { full_name, email } = await currentSession();
  return (
    <>
      <h1 className="sr-only">Home</h1>
      <section className="relative overflow-hidden rounded-lg bg-ink p-8 text-onink sm:p-10">
        <div
          aria-hidden="true"
          className="absolute inset-y-0 right-0 w-3/5 bg-[url(/lattice.svg)] bg-[length:720px] bg-right-top [mask-image:linear-gradient(to_right,transparent,black)]"
        />
        <div className="relative">
          <p className="text-[30px] leading-9 font-medium tracking-[-0.01em] break-words">{full_name}</p>
          <p className="mt-1 break-all text-onink/70">{email}</p>
          <p className="mt-16 max-w-[38ch]">
            Your account is ready. You will be able to hold a balance and pay here once wallets open.
          </p>
        </div>
      </section>
    </>
  );
}
