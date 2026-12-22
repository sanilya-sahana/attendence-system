import { expect, test } from "@playwright/test";
// Node's Buffer, which setInputFiles needs (the frontend has no Node type package).
declare const Buffer: { from(text: string): never };

import { createSession, generateQr, organiserPage, phoneContext, qrLink, reset, signIn } from "./helpers";

test.beforeEach(async ({ request }) => reset(request));

test("paste a list, see missing people, the count and Not on list", async ({ browser, request }) => {
  const page = await organiserPage(browser, request);
  const { id } = await createSession(page, { title: "Data protection refresher" });
  await generateQr(page, id);

  await page.goto(`/sessions/${id}`);
  await page.getByRole("link", { name: "Expected list" }).click();
  await page.getByLabel("Emails").fill("sam.lee@contoso.com, Ana.Ruiz@fabrikam.com; zed@tailspintoys.com\nbroken@");
  await page.getByRole("button", { name: "Save list" }).click();
  await expect(page.getByRole("heading", { name: "3 emails found and saved" })).toBeVisible();
  await expect(page.getByText("1 entry could not be read: broken@")).toBeVisible();

  const phone = await (await phoneContext(browser)).newPage();
  await signIn(phone, "sam.lee@contoso.com", "Sam Lee");
  await phone.goto(await qrLink(request, id));
  await expect(phone.getByText("Attendance recorded")).toBeVisible();
  const other = await (await phoneContext(browser)).newPage();
  await signIn(other, "carol@tailspintoys.com", "Carol Visitor");
  await other.goto(await qrLink(request, id));
  await expect(other.getByText("Attendance recorded")).toBeVisible();

  await page.goto(`/sessions/${id}`);
  await expect(page.getByRole("heading", { name: "1 of 3 attended" })).toBeVisible();
  await expect(page.getByRole("img", { name: "1 of 3 attended" })).toBeVisible();
  await expect(page.getByRole("row").filter({ hasText: "Carol Visitor" })).toContainText("Not on list");
  await expect(page.getByRole("row").filter({ hasText: "Sam Lee" })).not.toContainText("Not on list");
  await page.getByText("Missing", { exact: true }).click();
  const missing = page.getByRole("list", { name: "Missing people" });
  await expect(missing).toContainText("ana.ruiz@fabrikam.com");
  await expect(missing).toContainText("zed@tailspintoys.com");
  await expect(missing.getByRole("listitem")).toHaveCount(2);

  await page.goto("/sessions");
  await expect(page.getByRole("article", { name: "Data protection refresher" })).toContainText("Expected list of 3 people");
});

test("choose a CSV file for the list", async ({ browser, request }) => {
  const page = await organiserPage(browser, request);
  const { id } = await createSession(page);
  await page.goto(`/sessions/${id}/expected`);
  await expect(page.getByRole("link", { name: "Quarterly safety briefing" })).toBeVisible();
  await page.getByLabel("Or choose a CSV file").setInputFiles({
    name: "people.csv", mimeType: "text/csv",
    buffer: Buffer.from('Name,Email\r\n"Sam Lee",sam.lee@contoso.com\r\n"Ana Ruiz",ana.ruiz@fabrikam.com\r\n'),
  });
  await expect(page.getByLabel("Emails")).toHaveValue(/sam\.lee@contoso\.com/);
  await page.getByRole("button", { name: "Save list" }).click();
  await expect(page.getByRole("heading", { name: "2 emails found and saved" })).toBeVisible();
});
