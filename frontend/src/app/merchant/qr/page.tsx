import { currentShop } from "@/features/merchants/shop";
import { Receive } from "@/features/wallet/receive";
import { config } from "@/config/server";
export const metadata = { title: "Shop QR" };
export default async function ShopQR() {
  const shop = await currentShop();
  return (
    <section className="form-sheet">
      <h1 className="mb-5">Shop QR</h1>
      {shop.status === "approved" ? (
        <Receive name={shop.name} id={shop.pay_id} base={config.publicUrl} />
      ) : (
        "Your shop must be approved to receive payments."
      )}
    </section>
  );
}
