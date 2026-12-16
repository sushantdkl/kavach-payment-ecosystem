"use client";
import { useState, useEffect } from "react";
import { Copy } from "@/components/shared/copy";
import { Field } from "@/components/ui/field";
import { Button } from "@/components/ui/button";
import { paisa } from "@/lib/money";

export function Receive({ base, id, name }: { base: string; id: string; name: string }) {
  const [typed, set] = useState("");
  const [qr, show] = useState({ src: "", url: "" });
  const [notice, tell] = useState("");
  const amount = paisa(typed);
  const invalid = !!typed && (!amount || amount > 1_000_000_000);
  const link = base + "/to/" + id + (typed ? "?amount=" + amount : "");
  useEffect(() => {
    let active = true;
    tell("");
    if (!invalid)
      import("qrcode")
        .then((q) => q.toDataURL(link, { width: 600, margin: 4, errorCorrectionLevel: "M" }))
        .then((src) => {
          if (active) show({ src, url: link });
        })
        .catch(() => {
          if (active) tell("QR unavailable. Share your payment ID instead.");
        });
    return () => {
      active = false;
    };
  }, [link, invalid]);
  async function share() {
    try {
      const blob = Uint8Array.from(atob(qr.src.split(",")[1]!), (c) => c.charCodeAt(0));
      const files = [new File([blob], "Kavach-" + id + ".png", { type: "image/png" })];
      if (navigator.canShare?.({ files })) await navigator.share({ files, title: name });
      else if (navigator.share) await navigator.share({ url: link, title: name });
      else {
        await navigator.clipboard.writeText(link);
        tell("Payment link copied. Paste it to share.");
      }
    } catch (e) {
      if ((e as Error).name !== "AbortError") tell("Use Download QR or copy the payment ID.");
    }
  }
  return (
    <div className="grid min-w-0 gap-4">
      <div className="text-center">
        <h2>{name}</h2>
        <p className="font-mono">{id}</p>
      </div>
      {!invalid && link === qr.url && (
        <>
          <img
            className="mx-auto w-full max-w-[250px]"
            width="250"
            height="250"
            src={qr.src}
            alt={"Kavach Pay receiving QR for " + name}
          />
          <div className="flex flex-wrap items-center justify-center gap-3">
            <Button type="button" onClick={share}>
              Share QR
            </Button>
            <a href={qr.src} download={"Kavach-" + id + ".png"} className="py-3 font-semibold text-accent underline">
              Download QR
            </a>
          </div>
        </>
      )}
      {notice && <p role="status">{notice}</p>}
      <Field
        label="Requested amount in rupees (optional)"
        name="amount"
        inputMode="decimal"
        value={typed}
        onChange={(e) => set(e.target.value)}
        error={invalid ? "Enter a positive amount up to Rs. 1,00,00,000." : undefined}
      />
      <Copy label="Copy payment ID" text={id} />
      <p className="text-sm text-muted">
        Kavach Pay only. Check for a new transaction before treating a payment as received.
      </p>
    </div>
  );
}
