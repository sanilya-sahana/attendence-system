import { expect, test } from "@playwright/test";
import { addPerson, reset, signIn } from "./helpers";

test.beforeEach(async ({ page, request }) => {
  await reset(request);
  await addPerson(request, "olu@contoso.com");
  await signIn(page, "olu@contoso.com", "Olu Owner");
});

async function fillSession(page: import("@playwright/test").Page, title: string, zone = "America/New_York") {
  await page.getByLabel("Title", { exact: true }).fill(title);
  await page.getByLabel("Date", { exact: true }).fill("2030-01-15");
  await page.getByLabel("Start", { exact: true }).fill("09:00");
  await page.getByLabel("End", { exact: true }).fill("10:30");
  await page.getByLabel("Time zone").selectOption(zone);
}

test("create a session in another time zone and see its times with that zone", async ({ page }) => {
  await page.getByRole("link", { name: "New session" }).click();
  await fillSession(page, "Supplier onboarding call");
  await page.getByRole("button", { name: "Save session" }).click();
  await expect(page.getByRole("heading", { name: "Supplier onboarding call" })).toBeVisible();
  await expect(page.getByText("Tue 15 Jan 2030, 09:00–10:30 GMT-5")).toBeVisible();
  await expect(page.getByText("No one has been recorded yet.")).toBeVisible();

  await page.getByRole("link", { name: "Sessions", exact: true }).first().click();
  const upcoming = page.locator("section", { has: page.getByRole("heading", { name: "Upcoming" }) });
  await expect(upcoming.getByRole("link", { name: /Supplier onboarding call/ })).toContainText("09:00–10:30 GMT-5");
});

test("the form refuses an end before the start", async ({ page }) => {
  await page.goto("/sessions/new");
  await fillSession(page, "Backwards", "Europe/London");
  await page.getByLabel("End", { exact: true }).fill("08:00");
  await page.getByRole("button", { name: "Save session" }).click();
  await expect(page.getByText("The end must be after the start.")).toBeVisible();
  await expect(page).toHaveURL(/\/sessions\/new$/);
});

test("edit a session", async ({ page }) => {
  await page.goto("/sessions/new");
  await fillSession(page, "Draft title", "Europe/London");
  await page.getByRole("button", { name: "Save session" }).click();
  await page.getByRole("link", { name: "Edit" }).click();
  await expect(page.getByLabel("Title", { exact: true })).toHaveValue("Draft title");
  await expect(page.getByLabel("Start", { exact: true })).toHaveValue("09:00");
  await page.getByLabel("Title", { exact: true }).fill("Final title");
  await page.getByLabel("Start", { exact: true }).fill("09:30");
  await page.getByRole("button", { name: "Save session" }).click();
  await expect(page.getByRole("heading", { name: "Final title" })).toBeVisible();
  await expect(page.getByText("Tue 15 Jan 2030, 09:30–10:30 GMT")).toBeVisible();
});

test("a live code puts the session under Taking attendance now with a countdown", async ({ page }) => {
  await page.goto("/sessions/new");
  await fillSession(page, "Live one", "Europe/London");
  await page.getByRole("button", { name: "Save session" }).click();
  await page.getByRole("link", { name: "Show QR code" }).click();
  await page.getByRole("button", { name: "Generate QR code" }).click();
  await expect(page.getByRole("img", { name: "QR code for Live one" })).toBeVisible();
  await page.goto("/sessions");
  const live = page.locator("section", { has: page.getByRole("heading", { name: "Taking attendance now" }) });
  await expect(live.getByRole("article", { name: "Live one" })).toContainText(/Valid until \d\d:\d\d (GMT|BST), \d\d:\d\d left/);
  await expect(live.getByRole("article")).toContainText("0");
});

test("delete a session after confirming", async ({ page }) => {
  await page.goto("/sessions/new");
  await fillSession(page, "To delete", "Europe/London");
  await page.getByRole("button", { name: "Save session" }).click();
  await page.getByRole("button", { name: "Delete session" }).click();
  const dialog = page.getByRole("dialog", { name: "Delete this session?" });
  await expect(dialog).toContainText("This deletes the session and its 0 attendance records. You cannot undo this.");
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByRole("heading", { name: "To delete" })).toBeVisible();
  await page.getByRole("button", { name: "Delete session" }).click();
  await dialog.getByRole("button", { name: "Delete session" }).click();
  await expect(page).toHaveURL(/\/sessions$/);
  await expect(page.getByText("To delete")).toHaveCount(0);
});
