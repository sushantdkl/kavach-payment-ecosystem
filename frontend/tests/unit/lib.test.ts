import { describe, expect, it } from "vitest";
import { nextPage } from "../../src/lib/next-page";
import { paisa, rupees } from "../../src/lib/money";
import { csv, readDays } from "../../src/lib/report";

describe("money", () => {
  it.each([
    ["250", 25_000],
    ["99.5", 9_950],
    ["0.07", 7],
    ["1,00,000", 10_000_000],
    ["Rs. 12.30", 1_230],
    ["1.15", 115], // 1.15 * 100 is 114.99999999999999 with floating-point numbers
    ["0", 0],
  ])("reads %s", (text, amount) => expect(paisa(text)).toBe(amount));

  it.each(["", "abc", "-5", "1.234", "1e3", ".5", "5.", "12345678901", "१२"])("refuses %j", (text) => expect(paisa(text)).toBeNull());

  it("writes amounts", () => {
    expect(rupees(0)).toBe("0.00");
    expect(rupees(5)).toBe("0.05");
    expect(rupees(-123_456)).toBe("−1,234.56");
    expect(rupees(1_00_00_000_00)).toBe("1,00,00,000.00");
  });

  it("reads back what it writes", () => {
    for (let n = 0; n < 200_000; n += 37) expect(paisa(rupees(n))).toBe(n);
  });
});

describe("the page after signing in", () => {
  it("stays on this website", () => {
    expect(nextPage("/pay/pay_123?x=1")).toBe("/pay/pay_123?x=1");
    for (const bad of ["//evil.example", "/\\evil.example", "https://evil.example", "javascript:alert(1)", "/a\n//b", undefined, ["/a"]]) {
      expect(nextPage(bad)).toBe("/customer");
    }
  });
});

describe("reports", () => {
  it("cannot smuggle a formula into a spreadsheet", () => {
    expect(csv([{ name: '=HYPERLINK("x")', amount: -5 }])).toBe('name,amount\r\n"\'=HYPERLINK(""x"")",-5\r\n');
  });
  it("accepts known periods only", () => {
    expect(readDays("7")).toBe(7);
    expect(readDays("5000")).toBe(30);
    expect(readDays(undefined)).toBe(30);
  });
});
