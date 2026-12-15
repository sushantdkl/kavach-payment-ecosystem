import type { Metadata } from "next";
import Image from "next/image";
import { cookies } from "next/headers";
import { Brand } from "@/components/ui/brand";
import { ButtonLink } from "@/components/ui/button";
import { REFRESH } from "@/lib/cookies";

export const metadata: Metadata = { title: { absolute: "Kavach Pay" } };

const parts = [
  ["Send", "Enter an email, check the name, send. The other person has the money at once."],
  ["Pay", "Open a shop's link or scan its code. You see who you pay and how much before you agree."],
  ["Sell", "Open a shop, create a payment in seconds, return money when you need to."],
];

export default async function Landing() {
  const known = (await cookies()).has(REFRESH);
  return (
    <div className="mx-auto max-w-[1180px] px-6">
      <header className="flex items-center justify-between py-5">
        <Brand />
        {known ? (
          <ButtonLink href="/customer" size="small">
            Open your account
          </ButtonLink>
        ) : (
          <ButtonLink href="/sign-in" size="small" look="quiet">
            Sign in
          </ButtonLink>
        )}
      </header>
      <main>
        <section className="grid items-center gap-10 py-12 lg:grid-cols-[6fr_5fr] lg:gap-16 lg:py-20">
          <div>
            <h1 className="max-w-[14ch] text-[44px] leading-[1.06] tracking-[-0.03em] sm:text-[60px]">Pay people and shops, simply.</h1>
            <p className="mt-6 max-w-[44ch] text-[17px] leading-7 text-muted">
              A wallet for sending money, paying by link and running a small shop. It stays quick when everybody pays at once.
            </p>
            <div className="mt-9 flex flex-wrap gap-3">
              <ButtonLink href={known ? "/customer" : "/create-account"}>{known ? "Open your account" : "Create an account"}</ButtonLink>
            </div>
            <p className="mt-6 text-[13px] text-muted">Sandbox. No real money is held or moved.</p>
          </div>
          <figure>
            <div className="relative aspect-[4/5] overflow-hidden rounded-lg lg:max-h-[600px]">
              <Image src="/photos/durbar-square.jpg" alt="Tiered roofs of a brick and timber temple seen from below" fill priority sizes="(min-width: 1024px) 520px, 100vw" className="object-cover" />
            </div>
            <figcaption className="mt-3 text-[13px] text-muted">
              Kathmandu Durbar Square. Photo:{" "}
              <a href="https://commons.wikimedia.org/wiki/File:Kathmandu_Durbar_Square_-_2026.jpg" className="underline underline-offset-2">
                Jeena Maharjan, CC BY-SA 4.0
              </a>
            </figcaption>
          </figure>
        </section>
        <section className="grid gap-px border-y border-border md:grid-cols-3">
          {parts.map(([title, text]) => (
            <div key={title} className="py-8 md:px-8 md:first:pl-0 md:last:pr-0">
              <h2>{title}</h2>
              <p className="mt-2 max-w-[36ch] text-muted">{text}</p>
            </div>
          ))}
        </section>
      </main>
      <footer className="py-10 text-[13px] text-muted">A student research project on keeping payment services quick under sudden load.</footer>
    </div>
  );
}
