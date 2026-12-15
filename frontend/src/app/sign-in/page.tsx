import type { Metadata } from "next";
import { Entry } from "@/components/entry";
import { SignInForm } from "./form";

export const metadata: Metadata = { title: "Sign in" };

export default async function Page({ searchParams }: PageProps<"/sign-in">) {
  const { ended } = await searchParams;
  return (
    <Entry
      title="Sign in"
      photo={{
        src: "/photos/peacock-window.jpg",
        alt: "A carved wooden window in the shape of a peacock, set in a brick wall",
        place: "Peacock window, Gorkha Museum",
        credit: "Shadow Ayush, CC BY-SA 4.0",
        source: "https://commons.wikimedia.org/wiki/File:Beautifully_carved_peacock_window_at_Gorkha_Museum.jpg",
      }}
    >
      <SignInForm notice={ended ? "Your session has ended. Sign in again." : undefined} />
    </Entry>
  );
}
