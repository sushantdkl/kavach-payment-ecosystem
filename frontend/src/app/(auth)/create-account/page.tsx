import type { Metadata } from "next";
import { Entry } from "@/components/layouts/entry";
import { CreateAccountForm } from "@/features/auth/create-account-form";
import { nextPage } from "@/lib/next-page";

export const metadata: Metadata = { title: "Create account" };

export default async function Page({ searchParams }: PageProps<"/create-account">) {
  const { next } = await searchParams;
  return (
    <Entry
      title="Create your account"
      photo={{
        src: "/photos/durbar-square.jpg",
        alt: "Tiered roofs of a brick and timber temple seen from below",
      }}
    >
      <CreateAccountForm next={nextPage(next)} />
    </Entry>
  );
}
