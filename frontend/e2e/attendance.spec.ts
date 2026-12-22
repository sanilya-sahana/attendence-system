import { expect, test } from "@playwright/test";
import { createSession, generateQr, organiserPage, phoneContext, qrLink, reset, signIn } from "./helpers";

test.beforeEach(async ({ request }) => reset(request));

test("add manually, refuse a duplicate, remove an entry, and download the CSV", async ({ browser, request }) => {
  const page = await organiserPage(browser, request);
  const { id } = await createSession(page, { title: "Fire warden training" });
  await generateQr(page, id);

  const phone = await (await phoneContext(browser)).newPage();
  await signIn(phone, "sam.lee@contoso.com", "Sam Lee");
  await phone.goto(await qrLink(request, id));
  await expect(phone.getByText("Attendance recorded")).toBeVisible();

  await page.goto(`/sessions/${id}`);
  await expect(page.getByRole("heading", { name: "1 attended" })).toBeVisible();
  await page.getByRole("link", { name: "Add attendee" }).click();
  await page.getByLabel("Name").fill("Ana Ruiz");
  await page.getByLabel("Work email").fill("ana.ruiz@fabrikam.com");
  await page.getByLabel("Organisation (optional)").fill("Fabrikam Inc");
  await page.getByRole("button", { name: "Add attendee" }).click();

  await expect(page.getByRole("heading", { name: "2 attended" })).toBeVisible();
  const ana = page.getByRole("row").filter({ hasText: "Ana Ruiz" });
  await expect(ana).toContainText("Added manually");
  await expect(page.getByRole("row").filter({ hasText: "Sam Lee" })).toContainText("Scanned");

  // A duplicate email is refused.
  await page.goto(`/sessions/${id}/add`);
  await page.getByLabel("Name").fill("Ana again");
  await page.getByLabel("Work email").fill("ANA.RUIZ@fabrikam.com");
  await page.getByRole("button", { name: "Add attendee" }).click();
  await expect(page.getByText(/This person is already recorded at \d\d:\d\d GMT\./)).toBeVisible();

  // Remove Sam: the entry moves to Removed and the count drops.
  await page.goto(`/sessions/${id}`);
  await page.getByRole("button", { name: "Remove Sam Lee" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Remove" }).click();
  await expect(page.getByRole("heading", { name: "1 attended" })).toBeVisible();
  await page.getByText("Removed", { exact: true }).click();
  await expect(page.getByRole("list", { name: "Removed entries" })).toContainText("Sam Lee");
  await expect(page.getByRole("list", { name: "Removed entries" })).toContainText("by Olu Owner <olu@contoso.com>");

  // The CSV has both, with the removed entry after the present one.
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "Download CSV" }).click(),
  ]);
  expect(download.suggestedFilename()).toBe("attendance-2030-01-15-fire-warden-training.csv");
  const text = await (await page.request.get(`/api/sessions/${id}/attendance.csv`)).text();
  expect(text.charCodeAt(0)).toBe(0xfeff);
  const lines = text.slice(1).trim().split("\r\n");
  expect(lines[0]).toBe("Name,Email,Organisation,Status,Recorded at,Time zone,How recorded,Added by,Location check,On expected list,Removed by,Removed at");
  expect(lines[1]).toMatch(/^Ana Ruiz,ana\.ruiz@fabrikam\.com,Fabrikam Inc,Present,\d{4}-\d\d-\d\d \d\d:\d\d,Europe\/London,Added manually,Olu Owner <olu@contoso\.com>,Not checked,,,$/);
  expect(lines[2]).toMatch(/^Sam Lee,sam\.lee@contoso\.com,Contoso Ltd,Removed,.*,Scan,,Not checked,,Olu Owner <olu@contoso\.com>,\d{4}-\d\d-\d\d \d\d:\d\d$/);
  expect(lines).toHaveLength(3);

  // Sam can mark attendance again after removal.
  await phone.goto(await qrLink(request, id));
  await expect(phone.getByText("Attendance recorded")).toBeVisible();
});
