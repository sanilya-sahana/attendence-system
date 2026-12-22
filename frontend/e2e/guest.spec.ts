import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { addPerson, createSession, generateQr, organiserPage, qrLink, reset } from "./helpers";

async function guestSwitch(request: APIRequestContext, on: boolean) {
  expect((await request.post(`/__test/guest?on=${on}`)).ok()).toBeTruthy();
}

async function continueAsGuest(page: Page, name: string, email: string) {
  await expect(page.getByRole("link", { name: "Sign in with Microsoft" })).toBeVisible();
  const form = page.getByRole("form", { name: "Continue as guest" });
  await form.getByLabel("Full name").fill(name);
  await form.getByLabel("Email").fill(email);
  await form.getByRole("button", { name: "Continue as guest" }).click();
}

test.beforeEach(async ({ request }) => reset(request));

test("guest sign-in is not offered while the switch is off", async ({ page }) => {
  const options = page.waitForResponse("**/auth/options");
  await page.goto("/");
  expect(await (await options).json()).toEqual({ guest: false });
  await expect(page.getByRole("link", { name: "Sign in with Microsoft" })).toBeVisible();
  await expect(page.getByText("Continue as guest")).toHaveCount(0);
});

test("a guest scans, gives a name and email, and is recorded", async ({ browser, page, request }) => {
  const organiser = await organiserPage(browser, request);
  const sessionId = (await createSession(organiser)).id;
  await generateQr(organiser, sessionId, { minutes: 10 });
  await guestSwitch(request, true);

  await page.goto(await qrLink(request, sessionId));
  await expect(page).toHaveURL(/\/sign-in\?next=\/check-in$/);
  await continueAsGuest(page, "Gita Guest", "gita@example.com");
  await expect(page).toHaveURL(/\/check-in$/);
  const message = page.getByRole("status").filter({ hasText: "Attendance recorded" });
  await expect(message).toContainText("Gita Guest, Guest");

  await organiser.goto(`/sessions/${sessionId}`);
  await expect(organiser.getByText("Gita Guest")).toBeVisible();
  await organiser.context().close();
});

test("empty fields are explained and nothing is sent", async ({ page, request }) => {
  await guestSwitch(request, true);
  await page.goto("/sign-in?next=/my-attendance");
  await page.getByRole("button", { name: "Continue as guest" }).click();
  await expect(page.getByText("Enter your full name.")).toBeVisible();
  await expect(page.getByText(/Enter an email address/)).toBeVisible();
  await expect(page.getByLabel("Full name")).toHaveAttribute("aria-invalid", "true");
  await expect(page).toHaveURL(/\/sign-in/);
});

test("a guest with an organiser's email gets the organiser screens", async ({ page, request }) => {
  await addPerson(request, "olu@contoso.com");
  await guestSwitch(request, true);
  await page.goto("/sessions");
  await expect(page).toHaveURL(/\/sign-in\?next=\/sessions$/);
  await continueAsGuest(page, "Olu Owner", "olu@contoso.com");
  await expect(page).toHaveURL(/\/sessions$/);
  await expect(page.getByRole("heading", { name: "Sessions" })).toBeVisible();
});

test("Sign in with Microsoft still goes to Microsoft when guest sign-in is on", async ({ page, request }) => {
  await guestSwitch(request, true);
  await page.goto("/");
  await page.getByRole("link", { name: "Sign in with Microsoft" }).click();
  await expect(page.getByRole("heading", { name: /Fake Microsoft sign-in/ })).toBeVisible();
});
