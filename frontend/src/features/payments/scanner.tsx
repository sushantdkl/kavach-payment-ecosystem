"use client";
import { useActionState, useRef, useState, useEffect, startTransition } from "react";
import { IconCamera, IconPhoto } from "@tabler/icons-react";
import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/panel";
import { findPayment } from "./actions";

async function decode(source: ImageBitmap | HTMLVideoElement, w: number, h: number) {
  const scale = Math.min(1, 1200 / Math.max(w, h));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(w * scale);
  canvas.height = Math.round(h * scale);
  const ctx = canvas.getContext("2d")!;
  ctx.drawImage(source, 0, 0, canvas.width, canvas.height);
  const image = ctx.getImageData(0, 0, canvas.width, canvas.height);
  const jsQR = (await import("jsqr")).default;
  return jsQR(image.data, image.width, image.height)?.data;
}

export function Scanner() {
  const video = useRef<HTMLVideoElement>(null);
  const upload = useRef<HTMLInputElement>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => setReady(true), []);
  const [camera, open] = useState(false);
  const [error, warn] = useState("");
  const [busy, working] = useState(false);
  const [state, send, pending] = useActionState(findPayment, {});
  useEffect(() => {
    if (!camera) return;
    let cancelled = false,
      stream: MediaStream | undefined,
      timer: ReturnType<typeof setTimeout>;
    const stop = () => stream?.getTracks().forEach((track) => track.stop());
    const close = () => {
      stop();
      open(false);
    };
    const scan = async () => {
      const el = video.current;
      if (!el || cancelled) return;
      try {
        const code = el.readyState >= 2 ? await decode(el, el.videoWidth, el.videoHeight) : undefined;
        if (cancelled) return;
        if (code) {
          close();
          const data = new FormData();
          data.set("reference", code);
          startTransition(() => send(data));
          return;
        }
        timer = setTimeout(scan, 240);
      } catch {
        if (!cancelled) {
          close();
          warn("Cannot read the camera. Try uploading a QR image.");
        }
      }
    };
    async function start() {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: "environment" } },
          audio: false,
        });
        if (cancelled || !video.current) {
          stop();
          return;
        }
        video.current.srcObject = stream;
        await video.current.play();
        await scan();
      } catch {
        if (!cancelled) {
          close();
          warn("Camera unavailable. Allow camera access on localhost or HTTPS, upload an image or enter a payment ID.");
        }
      }
    }
    const visibility = () => {
      if (document.hidden) close();
    };
    document.addEventListener("visibilitychange", visibility);
    void start();
    return () => {
      cancelled = true;
      clearTimeout(timer);
      stop();
      document.removeEventListener("visibilitychange", visibility);
    };
  }, [camera, send]);
  async function read(file: File) {
    working(true);
    warn("");
    open(false);
    try {
      if (file.size > 10 * 1024 * 1024) {
        warn("Choose an image under 10 MB.");
        return;
      }
      const bitmap = await createImageBitmap(file);
      const code = await decode(bitmap, bitmap.width, bitmap.height).finally(() => bitmap.close());
      if (!code) {
        warn("No QR found. Use a clear image showing all four corners.");
        return;
      }
      const data = new FormData();
      data.set("reference", code);
      startTransition(() => send(data));
    } catch {
      warn("Cannot read this file. Use a PNG or JPEG image.");
    } finally {
      working(false);
    }
  }
  return (
    <div className="grid gap-4">
      {camera && (
        <video
          aria-label="Camera preview"
          ref={video}
          className="max-h-80 w-full rounded-md bg-ink"
          muted
          playsInline
        />
      )}
      <Button
        type="button"
        disabled={!ready || busy || pending}
        onClick={() => {
          warn("");
          open(!camera);
        }}
      >
        <IconCamera size={19} />
        {camera ? "Stop camera" : "Start camera"}
      </Button>
      <input
        hidden
        ref={upload}
        type="file"
        accept="image/png,image/jpeg,image/webp"
        onChange={(event) => {
          const file = event.currentTarget.files?.[0];
          event.currentTarget.value = "";
          if (file) void read(file);
        }}
      />
      <Button
        type="button"
        disabled={!ready || busy || pending}
        look="quiet"
        onClick={() => {
          open(false);
          upload.current?.click();
        }}
      >
        <IconPhoto size={19} />
        Upload QR image
      </Button>
      {pending || busy ? (
        <p role="status">Checking QR…</p>
      ) : !camera && (error || state.message) ? (
        <Notice tone="bad">{error || state.message}</Notice>
      ) : null}
    </div>
  );
}
