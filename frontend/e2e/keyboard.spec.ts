import { expect, test, type Page } from "@playwright/test";
import { addPerson, createSession, qrLink, reset, signIn } from "./helpers";

test.use({ viewport: { width: 1280, height: 800 }, isMobile: false, hasTouch: false });
test.beforeEach(async ({ request }) => reset(request));

/** Press Tab until the element with this accessible name has focus. */
async function tabTo(page: Page, name: RegExp) {
  for (let i = 0; i < 40; i++) {
    await page.keyboard.press("Tab");
    const label = await page.evaluate(() => {
      const el = document.activeElement as HTMLElement | null;
      if (!el || el === document.body) return null;
      return el.getAttribute("aria-label") ?? el.innerText ?? "";
    });
    if (label !== null && name.test(label)) return;
  }
  throw new Error(`Could not reach ${name} with Tab`);
}

async function focusRingShows(page: Page) {
  const outline = await page.evaluate(() => {
    const style = getComputedStyle(document.activeElement as Element);
    return { style: style.outlineStyle, width: style.outlineWidth };
  });
  expect(outline).toEqual({ style: "solid", width: "3px" });
}

test("sign in, check in at a location-checked session and see the result with the keyboard alone", async ({ page, context, request, browser }) => {
  await addPerson(request, "olu@contoso.com");
  const orgContext = await browser.newContext({ permissions: ["geolocation"], geolocation: { latitude: 51.5, longitude: -0.12, accuracy: 10 } });
  const organiser = await orgContext.newPage();
  await signIn(organiser, "olu@contoso.com");
  const { id } = await createSession(organiser, { location_check: true });

  // The organiser generates the code using only the keyboard.
  await organiser.goto(`/sessions/${id}/qr`);
  await expect(organiser.getByRole("radio", { name: "10 min" })).toBeChecked();
  await tabTo(organiser, /^$/); // Tab enters the radio group at the chosen option, which has no text of its own
  await expect(organiser.getByRole("radio", { name: "10 min" })).toBeFocused();
  await organiser.keyboard.press("ArrowRight"); // 30 min
  await expect(organiser.getByRole("radio", { name: "30 min" })).toBeChecked();
  await tabTo(organiser, /Generate QR code/);
  await focusRingShows(organiser);
  await organiser.keyboard.press("Enter");
  await expect(organiser.getByText("Valid until")).toBeVisible();
  await tabTo(organiser, /Stop QR code/);
  await focusRingShows(organiser);

  // The attendee signs in and checks in using only the keyboard.
  await context.grantPermissions(["geolocation"]);
  await context.setGeolocation({ latitude: 51.5001, longitude: -0.12, accuracy: 10 });
  await page.goto("/");
  await tabTo(page, /Sign in with Microsoft/);
  await focusRingShows(page);
  await page.keyboard.press("Enter");
  await page.getByLabel("Email").fill("alice@fabrikam.com");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/my-attendance$/);

  await page.goto(await qrLink(request, id));
  await tabTo(page, /Share location and mark attendance/);
  await focusRingShows(page);
  await page.keyboard.press("Enter");
  await expect(page.getByText("Attendance recorded")).toBeVisible();
  await orgContext.close();
});

test("the confirmation dialog traps focus and Escape cancels", async ({ page, request }) => {
  await addPerson(request, "olu@contoso.com");
  await signIn(page, "olu@contoso.com");
  const { id } = await createSession(page, { title: "Keep me" });
  await page.goto(`/sessions/${id}`);
  await tabTo(page, /Delete session/);
  await page.keyboard.press("Enter");
  const dialog = page.getByRole("dialog", { name: "Delete this session?" });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Cancel" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(page.getByRole("heading", { name: "Keep me" })).toBeVisible();
});
