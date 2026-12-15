import Image from "next/image";
import type { ReactNode } from "react";
import Link from "next/link";
import { Brand } from "@/components/ui/brand";

type Props = {
  title: string;
  photo: { src: string; alt: string; place: string; credit: string; source: string };
  children: ReactNode;
};

export function Entry({ title, photo, children }: Props) {
  return (
    <main className="grid min-h-dvh lg:grid-cols-[43fr_57fr]">
      <div className="flex flex-col px-6 py-10 sm:px-12 lg:px-[min(110px,7.6vw)]">
        <Link href="/" className="self-start rounded-md">
          <Brand />
        </Link>
        <div className="my-auto w-full max-w-[400px] py-12">
          <h1 className="mb-6">{title}</h1>
          {children}
        </div>
        <p className="text-[13px] text-muted">Sandbox. No real money is held or moved.</p>
      </div>
      <div className="relative hidden lg:block">
        <Image src={photo.src} alt={photo.alt} fill priority sizes="57vw" className="object-cover" />
        <p className="absolute bottom-6 left-6 text-[13px] text-white [text-shadow:0_1px_3px_rgb(0_0_0/.7)]">
          {photo.place}. Photo:{" "}
          <a href={photo.source} className="underline underline-offset-2">
            {photo.credit}
          </a>
        </p>
      </div>
    </main>
  );
}
