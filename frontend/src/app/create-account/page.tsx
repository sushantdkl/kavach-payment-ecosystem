import type { Metadata } from "next";
import { Entry } from "@/components/entry";
import { CreateAccountForm } from "./form";

export const metadata: Metadata = { title: "Create account" };

export default function Page() {
  return (
    <Entry
      title="Create your account"
      photo={{
        src: "/photos/durbar-square.jpg",
        alt: "Tiered roofs of a brick and timber temple seen from below",
        place: "Kathmandu Durbar Square",
        credit: "Jeena Maharjan, CC BY-SA 4.0",
        source: "https://commons.wikimedia.org/wiki/File:Kathmandu_Durbar_Square_-_2026.jpg",
      }}
    >
      <CreateAccountForm />
    </Entry>
  );
}
