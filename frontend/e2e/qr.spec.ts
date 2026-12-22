import { expect, test } from "@playwright/test";
import { advanceClock, createSession, organiserPage, phoneContext, qrLink, reset } from "./helpers";

test.beforeEach(async ({ request }) => reset(request));

test("generate, replace and stop codes; old links stop working", async ({ browser, request }) => {
  const page = await organiserPage(browser, request);
  const { id } = await createSession(page);
  await page.goto(`/sessions/${id}/qr`);
  await expect(page.getByRole("radio", { name: "10 min" })).toBeChecked();
  await page.getByRole("button", { name: "Generate QR code" }).click();
  await expect(page.getByText("Valid until")).toBeVisible();
  const first = await qrLink(request, id);

  await page.getByRole("button", { name: "New QR code" }).click();
  await page.getByRole("radio", { name: "30 min" }).check();
  await page.getByRole("button", { name: "Generate QR code" }).click();
  await expect(page.getByText("Valid until")).toBeVisible();
  const second = await qrLink(request, id);
  expect(second).not.toBe(first);

  const phone = await (await phoneContext(browser)).newPage();
  await phone.goto(first);
  await expect(phone.getByRole("heading", { name: "This QR code has expired" })).toBeVisible();

  await page.getByRole("button", { name: "Stop QR code" }).click();
  await expect(page.getByRole("button", { name: "Generate QR code" })).toBeVisible();
  await phone.goto(second);
  await expect(phone.getByRole("heading", { name: "This QR code has expired" })).toBeVisible();
});

test("reloading the QR screen reopens the same code", async ({ browser, request }) => {
  const page = await organiserPage(browser, request);
  const { id } = await createSession(page, { title: "Reopen me" });
  await page.goto(`/sessions/${id}/qr`);
  await page.getByRole("button", { name: "Generate QR code" }).click();
  const img = page.getByRole("img", { name: "QR code for Reopen me" });
  const src = await img.getAttribute("src");
  await page.reload();
  await expect(img).toHaveAttribute("src", src!);
});

test("full screen is offered on desktop only", async ({ browser, request }) => {
  const page = await organiserPage(browser, request);
  const { id } = await createSession(page);
  await page.goto(`/sessions/${id}/qr`);
  await page.getByRole("button", { name: "Generate QR code" }).click();
  await expect(page.getByRole("button", { name: "Full screen" })).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole("button", { name: "Full screen" })).toBeHidden();
});

test("the QR screen notices when the code expires", async ({ browser, request }) => {
  const page = await organiserPage(browser, request);
  const { id } = await createSession(page);
  await page.goto(`/sessions/${id}/qr`);
  await page.getByRole("button", { name: "Generate QR code" }).click();
  await expect(page.getByText("Valid until")).toBeVisible();
  await advanceClock(request, 11);
  await expect(page.getByRole("heading", { name: "This QR code has expired" })).toBeVisible({ timeout: 10_000 });
  await expect(page.getByText("Generate a new one to keep taking attendance.")).toBeVisible();
});

test("a code over an hour without the location check shows the warning", async ({ browser, request }) => {
  const page = await organiserPage(browser, request);
  const { id } = await createSession(page);
  await page.goto(`/sessions/${id}/qr`);
  const warning = page.getByText("Codes that last over an hour are easier to pass on");
  await expect(warning).toBeHidden();
  await page.getByRole("radio", { name: "4 h", exact: true }).check();
  await expect(warning).toBeVisible();
  await page.getByRole("radio", { name: "Custom" }).check();
  await page.getByLabel("Minutes (1 to 1,440)").fill("1441");
  await expect(page.getByText("Enter a whole number of minutes from 1 to 1,440.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Generate QR code" })).toBeDisabled();
});
