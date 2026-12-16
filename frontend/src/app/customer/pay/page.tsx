import Link from "next/link";
import { PageTitle } from "@/components/ui/panel";
import { FindForm } from "@/features/payments/forms";
import { Scanner } from "@/features/payments/scanner";
export const metadata = { title: "Scan & pay" };
export default function PayPage() {
  return (
    <section className="form-sheet">
      <PageTitle note="Scan a Kavach Pay code. Check the recipient and amount before you approve.">
        Scan & pay
      </PageTitle>
      <Scanner />
      <h2 id="manual" className="mb-4 mt-6 border-t border-border pt-5">
        Enter details manually
      </h2>
      <FindForm />
      <Link href="/customer/send" className="mt-4 inline-block py-2 font-medium text-accent underline">
        Send by email
      </Link>
    </section>
  );
}
