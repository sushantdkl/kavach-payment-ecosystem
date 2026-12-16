import Image from "next/image";
import type { ReactNode } from "react";
import Link from "next/link";
import { Brand } from "@/components/ui/brand";

export function Entry({
  title,
  photo,
  children,
}: {
  title: string;
  photo: { src: string; alt: string };
  children: ReactNode;
}) {
  return (
    <main className="mx-auto grid min-h-dvh max-w-[1520px] bg-white lg:grid-cols-2">
      <div className="mx-auto flex w-full max-w-[500px] flex-col gap-8 px-6 py-8 sm:px-10">
        <Link href="/" className="self-start">
          <Brand />
        </Link>
        <div className="my-auto">
          <p className="eyebrow">Sandbox wallet</p>
          <h1 className="mb-6 mt-2">{title}</h1>
          {children}
        </div>
        <p className="text-sm text-muted">
          No real money is held or moved.{" "}
          <Link className="underline" href="/credits">
            Photo credits
          </Link>
        </p>
      </div>
      <div className="relative m-5 hidden overflow-hidden rounded-lg bg-ink lg:block">
        <Image src={photo.src} alt={photo.alt} fill priority sizes="50vw" className="object-cover" />
      </div>
    </main>
  );
}
