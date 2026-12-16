import { test, expect, type Page } from "@playwright/test";
import { randomUUID } from "node:crypto";

const pin = "7295";
async function signUp(page: Page, name: string) {
  const email = randomUUID() + "@sandbox.example";
  const password = randomUUID();
  await page.goto("/create-account");
  await page.locator("[name=full_name]").fill(name);
  await page.locator("[name=email]").fill(email);
  await page.locator("[name=password]").fill(password);
  await page.locator("[name=pin]").fill(pin);
  await page.locator("[name=confirm]").fill(pin);
  await page.getByRole("button", { name: "Create account" }).click();
  const code = await page.locator("code").innerText();
  await page.getByText("I saved my code").click();
  await expect(page).toHaveURL(/customer$/);
  return { email, password, code };
}

test("uploaded and camera QR resolve to the same wallet, incoming receipt is committed", async ({ browser }) => {
  test.setTimeout(200000);
  const payer = await browser.newPage({ viewport: { width: 360, height: 820 } });
  const receiver = await browser.newPage({ viewport: { width: 390, height: 844 } });
  await signUp(receiver, "QR Receiver");
  await signUp(payer, "QR Sender");
  await payer.goto("/customer/add");
  await payer.locator("input[name=amount]").fill("100");
  await payer.getByRole("button", { name: "Add money" }).click();
  await expect(payer.getByText("Transaction confirmed.")).toBeVisible();
  await receiver.goto("/customer/receive");
  await receiver.locator("input[name=amount]").fill("12.50");
  const img = receiver.locator("img[alt^='Kavach Pay receiving']");
  await expect(img).toBeVisible();
  await receiver.waitForTimeout(500);
  const src = (await img.getAttribute("src"))!;
  await payer.goto("/customer/pay");
  const choosing = payer.waitForEvent("filechooser");
  await payer.getByRole("button", { name: "Upload QR image" }).click();
  await (await choosing).setFiles({
    name: "receive.png",
    mimeType: "image/png",
    buffer: Buffer.from(src.split(",")[1]!, "base64"),
  });
  await expect(payer.getByText("QR Receiver")).toBeVisible();
  await expect(payer.locator("[name=amount]")).toHaveValue("12.50");
  await payer.getByRole("button", { name: "Continue" }).click();
  await payer.locator("[name=pin]").fill(pin);
  await payer.getByRole("button", { name: "Send Rs. 12.50" }).click();
  await expect(payer.getByText("Transaction confirmed.")).toBeVisible();
  await expect(receiver.getByText("QR Sender")).toBeVisible({ timeout: 35000 });
  await expect(receiver.getByText(/Available balance.*12.50/)).toBeVisible();

  await payer.goto("/customer/pay");
  // Supply a real, generated QR as video frames without requiring physical webcam hardware.
  await payer.evaluate(async (url) => {
    const img = new Image();
    img.src = url;
    await img.decode();
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 600;
    const ctx = canvas.getContext("2d")!;
    const stream = canvas.captureStream(10);
    const timer = setInterval(() => ctx.drawImage(img, 0, 0), 100);
    const track = stream.getVideoTracks()[0]!;
    const stop = track.stop.bind(track);
    track.stop = () => {
      stop();
      clearInterval(timer);
      sessionStorage.setItem("cameraState", track.readyState);
    };
    navigator.mediaDevices.getUserMedia = async () => stream;
  }, src);
  await payer.getByText("Start camera").click();
  await expect(payer.getByText("QR Receiver")).toBeVisible();
  expect(await payer.evaluate(() => sessionStorage.getItem("cameraState"))).toBe("ended");
  await payer.goto("/customer/pay");
  await payer.evaluate(() => {
    navigator.mediaDevices.getUserMedia = async () => {
      throw new DOMException("Denied", "NotAllowedError");
    };
  });
  await payer.getByText("Start camera").click();
  await expect(payer.locator("main").getByRole("alert")).toContainText("Camera unavailable");
  await payer.locator("[name=reference]").fill("000201010212");
  await payer.getByRole("button", { name: "Continue" }).click();
  await expect(payer.getByText(/belongs to a bank/)).toBeVisible();
  await payer.close();
  await receiver.close();
});

test("trusted sign-in and one-time recovery", async ({ page }) => {
  const { email, password, code } = await signUp(page, "Recovery Owner");
  await page.goto("/customer/security");
  const trust = page.locator("form").filter({ hasText: "Trust this browser" });
  await trust.locator("[name=password]").fill(password);
  await trust.getByRole("button", { name: "Trust this browser" }).click();
  await expect(page.getByText("Quick sign-in enabled.")).toBeVisible();
  await page.getByRole("button", { name: "Sign out", exact: true }).first().click();
  await page.getByText("Sign in with MPIN").click();
  await page.locator("[name=pin]").fill(pin);
  await page.getByRole("button", { name: "Unlock wallet" }).click();
  await expect(page).toHaveURL(/customer$/);
  await page.goto("/recover");
  await page.locator("[name=email]").fill(email);
  await page.locator("[name=code]").fill(code);
  const replacement = randomUUID();
  for (const field of ["password", "repeat"]) await page.locator("[name=" + field + "]").fill(replacement);
  await page.getByRole("button", { name: "Reset password" }).click();
  await expect(page.getByText(/Password reset/)).toBeVisible();
  await expect(page.getByText("Sign in with MPIN")).toHaveCount(0);
  await page.locator("[name=email]").fill(email);
  await page.locator("[name=password]").fill(replacement);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL(/customer$/);
});
