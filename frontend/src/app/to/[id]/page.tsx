import { redirect, notFound } from "next/navigation";
export default async function To({ params, searchParams }: PageProps<"/to/[id]">) {
  const { id } = await params;
  const { amount } = await searchParams;
  if (
    !/^K[PM][0-9]{10}$/.test(id) ||
    (amount !== undefined &&
      (typeof amount !== "string" ||
        !/^[0-9]{1,10}$/.test(amount) ||
        Number(amount) < 1 ||
        Number(amount) > 1_000_000_000))
  )
    notFound();
  redirect("/customer/send?to=" + id + (amount ? "&amount=" + amount : ""));
}
