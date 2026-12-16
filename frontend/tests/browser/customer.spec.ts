import { type Browser, expect, type Page, test } from "@playwright/test";

const stamp = Date.now().toString(36);
const password = `q7${Math.random().toString(36).slice(2, 6).padEnd(4, "w")}`; // the shortest allowed
const person = (name: string) => ({
  name: `${name} ${stamp}`,
  email: `${name.toLowerCase()}.${stamp}@sandbox.example`,
});
const [asha, bikram] = [person("Asha"), person("Bikram")];

async function join(browser: Browser, who: { name: string; email: string }): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  await page.goto("/create-account");
  await page.getByLabel("Full name").fill(who.name);
  await page.getByLabel("Email").fill(who.email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Show Password", exact: true }).click();
  await expect(page.locator("input[name=password]")).toHaveAttribute("type", "text");
  await page.getByRole("button", { name: "Hide Password", exact: true }).click();
  await page.getByLabel("New MPIN", { exact: true }).fill("7295");
  await page.getByLabel("Confirm MPIN", { exact: true }).fill("7295");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByText("I saved my code").click();
  await expect(page).toHaveURL(/\/customer$/);
  return page;
}

test.describe.configure({ mode: "serial" });

let sender: Page;
let receiver: Page;

test.beforeAll(async ({ browser }) => {
  receiver = await join(browser, bikram);
  sender = await join(browser, asha);
});

test("a new account is honestly empty", async () => {
  await expect(sender.getByText("Rs. 0.00")).toBeVisible();
  await expect(sender.getByText("No activity yet")).toBeVisible();
});

test("money is added and shown with a receipt", async () => {
  await sender.goto("/customer/add");
  await sender.getByLabel("Amount in rupees").fill("abc");
  await sender.getByRole("button", { name: "Add money" }).click();
  await expect(sender.getByText("Enter an amount in rupees")).toBeVisible();
  await sender.getByLabel("Amount in rupees").fill("1,000.50");
  await sender.getByRole("button", { name: "Add money" }).click();
  await expect(sender.getByText("Transaction confirmed.")).toBeVisible();
  await expect(sender.getByText("Rs. 1,000.50").first()).toBeVisible();
});

test("the sender checks the name before money moves", async () => {
  await sender.goto("/customer/send");
  await sender.getByLabel("Recipient email or payment ID").fill(bikram.email);
  await sender.getByLabel("Amount in rupees").fill("250.25");
  await sender.getByLabel("Note (optional)").fill("Lunch");
  await sender.getByRole("button", { name: "Continue" }).click();
  await expect(sender.getByText(bikram.name)).toBeVisible();
  const reviewed = sender.locator("input[name=paisa]");
  await reviewed.evaluate((input: HTMLInputElement) => {
    input.value = "1";
  });
  await sender.locator("input[name=pin]").fill("7295");
  await sender.getByRole("button", { name: "Send Rs. 250.25" }).click();
  await expect(sender.locator("main").getByRole("alert")).toContainText("Review the payment again");
  await reviewed.evaluate((input: HTMLInputElement) => {
    input.value = "25025";
  });
  await sender.locator("input[name=pin]").fill("7539");
  await sender.getByRole("button", { name: "Send Rs. 250.25" }).click();
  await expect(sender.locator("main").getByRole("alert")).toContainText("MPIN");
  await sender.locator("input[name=pin]").fill("7295");
  await sender.getByRole("button", { name: "Send Rs. 250.25" }).click();
  await expect(sender.getByText("Transaction confirmed.")).toBeVisible();

  await sender.goto("/customer");
  await expect(sender.getByText("Rs. 750.25")).toBeVisible();
  await receiver.goto("/customer");
  await expect(receiver.getByText("Rs. 250.25")).toBeVisible();
  await receiver.goto("/customer/history");
  await expect(receiver.getByText(asha.name)).toBeVisible();
});

test("too much money is refused and nothing moves", async () => {
  await sender.goto("/customer/send");
  await sender.getByLabel("Recipient email or payment ID").fill(bikram.email);
  await sender.getByLabel("Amount in rupees").fill("5000");
  await sender.getByRole("button", { name: "Continue" }).click();
  await expect(sender.locator("input[name=pin]")).toHaveCount(0);
  await expect(sender.locator("main").getByRole("alert").first()).toContainText(/balance/i);
  await sender.goto("/customer");
  await expect(sender.getByText("Rs. 750.25")).toBeVisible();
});

test("a person cannot see another person's receipt or the staff pages", async () => {
  await sender.goto("/customer/history");
  await sender.getByRole("link", { name: new RegExp(bikram.name) }).click();
  await expect(sender).toHaveURL(/history\/[0-9a-f-]{36}/);
  const receipt = new URL(sender.url()).pathname;
  await sender.goto("/customer/add");
  // The receiver has an own view of a transfer, so a top-up is the private one.
  await sender.goto("/customer/history?kind=top_up");
  await sender.getByRole("link", { name: /Sandbox funding/ }).click();
  await expect(sender).toHaveURL(/history\/[0-9a-f-]{36}/);
  const topUp = new URL(sender.url()).pathname;
  expect(topUp).not.toBe(receipt);
  await receiver.goto(topUp);
  await expect(receiver.getByText("There is nothing here")).toBeVisible();
  for (const page of ["/admin", "/admin/customers", "/kavach", "/kavach/models"]) {
    await receiver.goto(page);
    await expect(receiver.getByText("There is nothing here")).toBeVisible();
  }
});

test("a shop waits for approval", async () => {
  await receiver.goto("/merchant");
  await expect(receiver).toHaveURL(/\/merchant\/open$/);
  await receiver.getByLabel("Name of the shop").fill(`Tea ${stamp}`);
  await receiver.getByLabel("What you sell").fill("Tea");
  await receiver.getByRole("button", { name: "Send for review" }).click();
  await expect(receiver.getByText("We are checking your shop.")).toBeVisible();
});

test("a wrong password is refused without saying which part is wrong", async ({ browser }) => {
  const page = await (await browser.newContext()).newPage();
  await page.goto("/customer/send");
  await expect(page).toHaveURL(/\/sign-in\?next=%2Fcustomer%2Fsend/);
  await page.getByLabel("Email").fill(asha.email);
  await page.getByLabel("Password", { exact: true }).fill("not the password at all");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("The email or password is not right.")).toBeVisible();
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/customer\/send$/);
});

test("pages fit a small screen", async () => {
  await sender.setViewportSize({ width: 375, height: 812 });
  for (const path of ["/", "/customer", "/customer/send", "/customer/history", "/customer/security"]) {
    await sender.goto(path);
    expect(await sender.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  }
  await sender.setViewportSize({ width: 1280, height: 800 });
});

test("signing out ends the session", async () => {
  await sender.goto("/customer/security");
  await sender.getByRole("button", { name: "Sign out", exact: true }).first().click();
  await expect(sender).toHaveURL(/\/sign-in$/);
  await sender.goto("/customer");
  await expect(sender).toHaveURL(/\/sign-in/);
});
