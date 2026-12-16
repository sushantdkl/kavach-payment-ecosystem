import Image from "next/image";
import Link from "next/link";
import { cookies } from "next/headers";
import { Brand } from "@/components/ui/brand";
import { ButtonLink } from "@/components/ui/button";
import { REFRESH } from "@/lib/cookies";
import {
  IconArrowUpRight,
  IconArrowsExchange,
  IconQrcode,
  IconShieldCheck,
  IconBuildingStore,
} from "@tabler/icons-react";

const features = [
  {
    id: "wallet",
    Icon: IconArrowsExchange,
    title: "Send and receive",
    copy: "Find someone by email or payment ID. Check their name and the amount, then keep a receipt in your wallet.",
  },
  {
    id: "qr",
    Icon: IconQrcode,
    title: "Scan a Kavach QR",
    copy: "Use your camera or a saved image. To get paid, share your personal code with an optional amount.",
  },
  {
    id: "business",
    Icon: IconBuildingStore,
    title: "Run a shop",
    copy: "Display a counter QR or create a payment link. Track orders, issue refunds and download daily reports.",
  },
  {
    id: "security",
    Icon: IconShieldCheck,
    title: "Control access",
    copy: "Approve each payment with your MPIN. Review signed-in devices and end sessions from account settings.",
  },
];

export default async function Landing() {
  const known = (await cookies()).has(REFRESH);
  return (
    <div className="bg-white">
      <header className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-5 py-4 md:px-10">
        <Brand />
        <nav className="order-last flex w-full justify-between gap-4 text-sm font-medium md:order-none md:w-auto md:gap-9">
          <a className="py-3 hover:underline" href="#wallet">
            Personal
          </a>
          <a className="py-3 hover:underline" href="#business">
            Business
          </a>
          <a className="py-3 hover:underline" href="#security">
            Security
          </a>
        </nav>
        <ButtonLink href={known ? "/customer" : "/sign-in"} size="small" look="quiet">
          {known ? "My wallet" : "Sign in"}
          <IconArrowUpRight size={17} />
        </ButtonLink>
      </header>
      <main>
        <div className="mx-auto max-w-7xl px-3 md:px-8">
          <section className="grid overflow-hidden rounded-lg bg-ink text-white md:grid-cols-[1.1fr_1fr]">
            <div className="self-center px-6 py-12 sm:p-12 lg:p-16">
              <p className="eyebrow text-lime">Kavach Pay &nbsp; / &nbsp; Nepal</p>
              <h1 className="mt-5 text-[clamp(38px,4.4vw,60px)] leading-[1.08] tracking-[-.04em]">
                One wallet for people and shops.
              </h1>
              <p className="mt-6 max-w-[38ch] text-lg leading-7 text-white/85">
                Send rupees to a friend, scan a shop’s QR or collect payments for your business.
              </p>
              <Link
                className="mt-9 inline-flex min-h-12 items-center gap-4 rounded-md bg-lime px-5 font-semibold text-ink hover:bg-white"
                href={known ? "/customer" : "/create-account"}
              >
                {known ? "Open wallet" : "Create an account"}
                <IconArrowUpRight size={19} />
              </Link>
              <p className="mt-4 text-sm text-white/80">Research sandbox. No real money moves.</p>
            </div>
            <div className="relative min-h-64 md:min-h-[480px]">
              <Image
                src="/photos/durbar-square.jpg"
                alt="Wooden eaves and brickwork at Kathmandu Durbar Square"
                fill
                priority
                sizes="(min-width:768px) 48vw, 100vw"
                className="object-cover object-center"
              />
            </div>
          </section>
        </div>
        <section className="mx-auto grid max-w-6xl gap-x-16 px-6 py-10 sm:grid-cols-2 lg:py-14">
          {features.map(({ id, Icon, title, copy }) => (
            <div key={id} id={id} className="flex gap-5 border-b border-border py-7">
              <Icon size={26} className="text-accent" aria-hidden />
              <div>
                <h2>{title}</h2>
                <p className="mt-2 max-w-[44ch] text-muted">{copy}</p>
              </div>
            </div>
          ))}
        </section>
      </main>
      <footer className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-5 px-6 pb-10 text-sm text-muted">
        <Brand />
        <span>Sandbox wallet · NPR</span>
        <Link href="/sign-in">Sign in</Link>
        <Link href="/credits">Photo credits</Link>
      </footer>
    </div>
  );
}
