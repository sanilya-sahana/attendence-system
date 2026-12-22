import { expect, test } from "@playwright/test";
import { advanceClock, createSession, generateQr, organiserPage, qrLink, reset, signIn } from "./helpers";

test.beforeEach(async ({ request }) => reset(request));

test("My attendance lists attended sessions, newest first", async ({ page, browser, request }) => {
  const organiser = await organiserPage(browser, request);
  const first = await createSession(organiser, { title: "Morning briefing" });
  const second = await createSession(organiser, { title: "Afternoon review" });
  await generateQr(organiser, first.id);
  await generateQr(organiser, second.id);

  await signIn(page, "alice@fabrikam.com", "Alice Attendee");
  await expect(page.getByText("None yet.")).toBeVisible();
  await page.goto(await qrLink(request, first.id));
  await expect(page.getByText("Attendance recorded")).toBeVisible();
  await advanceClock(request, 2);
  await page.goto(await qrLink(request, second.id));
  await expect(page.getByText("Attendance recorded")).toBeVisible();

  await page.getByRole("link", { name: "My attendance" }).click();
  const items = page.getByRole("list", { name: "Sessions you attended" }).getByRole("listitem");
  await expect(items).toHaveCount(2);
  await expect(items.nth(0)).toContainText("Afternoon review");
  await expect(items.nth(1)).toContainText("Morning briefing");
  await expect(items.nth(0)).toContainText(/Recorded at\s\d\d:\d\d GMT/);
});
