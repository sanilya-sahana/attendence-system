import { expect, test, type Page } from "@playwright/test";
import { advanceClock, completeFakeSignIn, createSession, generateQr, organiserPage, qrLink, reset, signIn } from "./helpers";

let organiser: Page;
let sessionId: number;

test.beforeEach(async ({ browser, request }) => {
  await reset(request);
  organiser = await organiserPage(browser, request);
  sessionId = (await createSession(organiser)).id;
  await generateQr(organiser, sessionId, { minutes: 10 });
});

test.afterEach(async () => organiser.context().close());

test("signed-out scan, sign in, recorded, and the QR screen count goes up", async ({ page, request }) => {
  await organiser.goto(`/sessions/${sessionId}/qr`);
  await expect(organiser.getByTestId("attended")).toHaveText("0");

  await page.goto(await qrLink(request, sessionId));
  await completeFakeSignIn(page, "sam.lee@contoso.com", "Sam Lee");
  await expect(page).toHaveURL(/\/check-in$/);
  const message = page.getByRole("status").filter({ hasText: "Attendance recorded" });
  await expect(message).toBeVisible();
  await expect(message).toContainText("Quarterly safety briefing");
  await expect(message).toContainText("Tue 15 Jan 2030");
  await expect(message).toContainText(/09:00–10:30 GMT/);
  await expect(message).toContainText(/Recorded at \d\d:\d\d GMT/);
  await expect(message).toContainText("Sam Lee, Contoso Ltd");

  await expect(organiser.getByTestId("attended")).toHaveText("1", { timeout: 10_000 });
});

test("an attendee already signed in is recorded with no extra tap", async ({ page, request }) => {
  await signIn(page, "alice@fabrikam.com", "Alice Attendee");
  await page.goto(await qrLink(request, sessionId));
  await expect(page.getByText("Attendance recorded")).toBeVisible();
});

test("a second scan shows Already recorded with the first time", async ({ page, request }) => {
  await signIn(page, "alice@fabrikam.com");
  const link = await qrLink(request, sessionId);
  await page.goto(link);
  await expect(page.getByText("Attendance recorded")).toBeVisible();
  const first = (await page.getByText(/Recorded at/).textContent())!.match(/\d\d:\d\d GMT/)![0];
  await advanceClock(request, 2);
  await page.goto(link);
  await expect(page.getByRole("heading", { name: "Already recorded" })).toBeVisible();
  await expect(page.getByText(`was recorded at ${first}`)).toBeVisible();
});

test("an expired code says so", async ({ page, request }) => {
  const link = await qrLink(request, sessionId);
  await advanceClock(request, 11);
  await page.goto(link);
  await expect(page.getByRole("heading", { name: "This QR code has expired" })).toBeVisible();
  await expect(page.getByText("Ask the organiser to show a new one.")).toBeVisible();
});

test("a code that expires during sign-in still counts within ten minutes", async ({ page, request }) => {
  await advanceClock(request, 9); // one minute of the code left
  await page.goto(await qrLink(request, sessionId));
  await advanceClock(request, 5); // the code has now expired
  await completeFakeSignIn(page, "alice@fabrikam.com");
  await expect(page.getByText("Attendance recorded")).toBeVisible();
});

test("a scan older than ten minutes has timed out", async ({ page, request }) => {
  await page.goto(await qrLink(request, sessionId));
  await advanceClock(request, 11);
  await completeFakeSignIn(page, "alice@fabrikam.com");
  await expect(page.getByRole("heading", { name: "Your scan has timed out" })).toBeVisible();
});

test("a broken link says the link does not work", async ({ page }) => {
  await page.goto("/s/not-a-token");
  await expect(page.getByRole("heading", { name: "This link does not work" })).toBeVisible();
});

test("a deleted session's old link says expired", async ({ page, request }) => {
  const link = await qrLink(request, sessionId);
  await organiser.goto(`/sessions/${sessionId}`);
  await organiser.getByRole("button", { name: "Delete session" }).click();
  await organiser.getByRole("dialog").getByRole("button", { name: "Delete session" }).click();
  await expect(organiser).toHaveURL(/\/sessions$/);
  await page.goto(link);
  await expect(page.getByRole("heading", { name: "This link does not work" })).toBeVisible();
});
