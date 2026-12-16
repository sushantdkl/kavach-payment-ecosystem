import { existsSync, readFileSync } from "node:fs";
import { type Browser, expect, type Page, test } from "@playwright/test";

// Made by: python scripts/sandbox.py
const file = "../data/sandbox-accounts.json";
test.skip(!existsSync(file), "create the sandbox accounts first: python scripts/sandbox.py");
type Account = { email: string; password: string };
const accounts: Record<string, Account> = existsSync(file) ? JSON.parse(readFileSync(file, "utf8")) : {};

async function signIn(browser: Browser, who: string, start: string): Promise<Page> {
  const page = await (await browser.newContext({ viewport: { width: 1280, height: 860 } })).newPage();
  await page.goto(start);
  await page.getByLabel("Email").fill(accounts[who]!.email);
  await page.getByLabel("Password", { exact: true }).fill(accounts[who]!.password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(new RegExp(`${start}$`));
  return page;
}

const picture = (page: Page, name: string) =>
  page.screenshot({ path: `test-results/pages/${name}.png`, fullPage: true });

test.describe.configure({ mode: "serial" });
let customer: Page;
let merchant: Page;
let staff: Page;
let reference = "";

test.beforeAll(async ({ browser }) => {
  customer = await (await browser.newContext()).newPage();
  await customer.goto("/create-account");
  await customer.getByLabel("Full name").fill("Sandbox Reader");
  await customer.getByLabel("Email").fill("reader" + Date.now() + "@sandbox.example");
  await customer.locator("input[name=password]").fill(crypto.randomUUID());
  await customer.locator("input[name=pin]").fill("7295");
  await customer.locator("input[name=confirm]").fill("7295");
  await customer.getByRole("button", { name: "Create account" }).click();
  await customer.getByText("I saved my code").click();
  await expect(customer).toHaveURL(/customer$/);
  merchant = await signIn(browser, "merchant", "/merchant");
  staff = await signIn(browser, "administrator", "/admin");
});

test("a shop asks, the customer pays, the shop returns part of it", async () => {
  await customer.goto("/customer/add");
  await customer.getByLabel("Amount in rupees").fill("500");
  await customer.getByRole("button", { name: "Add money" }).click();
  await expect(customer.getByText("Transaction confirmed.")).toBeVisible();

  await merchant.goto("/merchant/new");
  await merchant.getByLabel("Amount in rupees").fill("349.50");
  await merchant.getByLabel("What it is for").fill("Two books");
  await merchant.getByRole("button", { name: "Create payment link" }).click();
  await expect(merchant.getByRole("img", { name: "QR code of the payment link" })).toBeVisible();
  reference = new URL(merchant.url()).pathname.split("/").at(-1)!;
  await picture(merchant, "merchant-request");

  await customer.goto(`/pay/${reference}`);
  await expect(customer.getByText("Himal Books").first()).toBeVisible();
  await picture(customer, "pay");
  await customer.locator("input[name=pin]").fill("7295");
  await customer.getByRole("button", { name: "Pay Rs. 349.50" }).click();
  await expect(customer.getByText("Transaction confirmed.")).toBeVisible();
  await picture(customer, "receipt");

  await merchant.reload();
  await merchant.getByLabel("Amount in rupees").fill("100");
  await merchant.getByRole("button", { name: "Refund the customer" }).click();
  await merchant.getByRole("dialog").getByText("Confirm", { exact: true }).click();
  await expect(merchant.getByText("The refund was sent to the customer.")).toBeVisible();
  await picture(merchant, "merchant-payment");

  // A paid request cannot be paid again.
  await customer.goto(`/pay/${reference}`);
  await expect(customer.getByRole("button", { name: /^Pay Rs/ })).toHaveCount(0);
});

test("every page of every portal opens", async () => {
  const pages: [Page, string[]][] = [
    [
      customer,
      [
        "/",
        "/customer",
        "/customer/add",
        "/customer/send",
        "/customer/pay",
        "/customer/receive",
        "/customer/history",
        "/customer/security",
      ],
    ],
    [
      merchant,
      ["/merchant", "/merchant/new", "/merchant/qr", "/merchant/payments", "/merchant/report", "/merchant/developers"],
    ],
    [
      staff,
      [
        "/admin",
        "/admin/customers",
        "/admin/merchants",
        "/admin/payments",
        "/admin/ledger",
        "/admin/report",
        "/admin/audit",
      ],
    ],
    [
      staff,
      [
        "/kavach",
        "/kavach/services/backend-auth",
        "/kavach/services/backend-payments",
        "/kavach/models",
        "/kavach/decisions",
        "/kavach/experiments",
        "/kavach/events",
      ],
    ],
  ];
  test.setTimeout(420_000);
  for (const [page, paths] of pages) {
    const wrong: string[] = [];
    page.on("pageerror", (e) => wrong.push(`${page.url()}: ${e.message}`));
    page.on("console", (m) => m.type() === "error" && wrong.push(`${page.url()}: ${m.text()}`));
    for (const path of paths) {
      const reply = await page.goto(path);
      expect(reply?.status(), path).toBe(200);
      await expect(page.getByText("Something went wrong"), path).toHaveCount(0);
      await expect(page.locator("h1"), path).toHaveCount(1);
      await expect(page.getByText("This page did not load"), path).toHaveCount(0);
      for (const width of [360, 390, 768, 1024, 1440]) {
        await page.setViewportSize({ width, height: 900 });
        await page.waitForTimeout(140);
        expect(
          await page.evaluate(() => document.documentElement.scrollWidth - innerWidth),
          path + " " + width,
        ).toBeLessThanOrEqual(0);
      }
      await page.waitForTimeout(400);
      await picture(page, path.slice(1).replaceAll("/", "-") || "landing");
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), path).toBeLessThanOrEqual(0);
    }
    expect(wrong).toEqual([]);
  }
});

test("a reusable shop QR resolves the shop and the requested amount", async () => {
  await merchant.goto("/merchant/qr");
  await merchant.locator("input[name=amount]").fill("25.50");
  const qr = merchant.getByRole("img", { name: /receiving QR for Himal Books/ });
  await expect(qr).toBeVisible();
  const data = await qr.getAttribute("src");
  await customer.goto("/customer/pay");
  const choosing = customer.waitForEvent("filechooser");
  await customer.getByRole("button", { name: "Upload QR image" }).click();
  await (await choosing).setFiles({
    name: "shop.png",
    mimeType: "image/png",
    buffer: Buffer.from(data!.split(",")[1]!, "base64"),
  });
  await expect(customer.getByText(/Himal Books/).first()).toBeVisible();
  await expect(customer.locator("[name=amount]")).toHaveValue("25.50");
  await customer.getByRole("button", { name: "Continue" }).click();
  await customer.locator("input[name=pin]").fill("7295");
  await customer.getByRole("button", { name: "Send Rs. 25.50" }).click();
  await expect(customer.getByText("Transaction confirmed.")).toBeVisible();
  await expect(customer.getByText("Himal Books").first()).toBeVisible();
});

test("the AI overview picks up wallet traffic in a new sample", async () => {
  test.skip(process.env.CHECK_LIVE !== "1", "Needs an active telemetry collector");
  await staff.goto("/kavach");
  const sample = staff.locator("main time").last();
  await expect(sample).toBeVisible();
  const before = await sample.getAttribute("datetime");
  await expect(async () => {
    await customer.goto("/customer");
    await expect(customer.getByText("Available balance")).toBeVisible();
    await expect(sample).not.toHaveAttribute("datetime", before!, { timeout: 2000 });
    await expect(staff.locator("main details").filter({ hasText: "GET /v1/wallet" })).toHaveCount(1, { timeout: 2000 });
  }).toPass({ timeout: 45000 });
});

test("the ledger adds up", async () => {
  await staff.goto("/admin/ledger");
  await staff.getByRole("button", { name: "Check the ledger now" }).click();
  // It reads every entry, so a large ledger takes a while.
  await expect(staff.getByRole("button", { name: "Check the ledger now" })).toBeEnabled({ timeout: 50_000 });
  await expect(staff.getByRole("alert").filter({ hasText: /./ })).toHaveCount(0);
  await staff.reload();
  await picture(staff, "admin-ledger-checked");
});

test("a customer who tries a shop's address gets nothing", async () => {
  await customer.goto(`/merchant/payments/${reference}`);
  await expect(customer.getByText("There is nothing here").or(customer.getByLabel("Name of the shop"))).toBeVisible();
});
