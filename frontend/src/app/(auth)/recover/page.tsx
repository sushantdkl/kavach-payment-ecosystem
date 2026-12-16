import Link from "next/link";
import { Entry } from "@/components/layouts/entry";
import { Recover } from "@/features/auth/security";
export default function Page() {
  return (
    <Entry
      title="Recover your account"
      photo={{ src: "/photos/peacock-window.jpg", alt: "Carved window at Gorkha Museum" }}
    >
      <Recover />
      <Link className="mt-4 inline-block py-2 text-accent underline" href="/sign-in">
        Back to sign in
      </Link>
    </Entry>
  );
}
