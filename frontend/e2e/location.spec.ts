import { devices, expect, test, type BrowserContext, type Page } from "@playwright/test";
import { addPerson, BASE, completeFakeSignIn, createSession, qrLink, reset, signIn } from "./helpers";

const ROOM = { latitude: 51.5074, longitude: -0.1278, accuracy: 15 };
// Metres north of the room as degrees of latitude (Earth radius 6,371,008.8 m)
const north = (m: number) => ({ ...ROOM, latitude: ROOM.latitude + (m / 6_371_008.8) * (180 / Math.PI) });

let organiserContext: BrowserContext;
let organiser: Page;
let sessionId: number;

async function phoneAt(browser: import("@playwright/test").Browser, position: typeof ROOM | null) {
  const context = await browser.newContext({
    ...devices["Pixel 7"], baseURL: BASE,
    permissions: position ? ["geolocation"] : [],
    geolocation: position ?? undefined,
  });
  return context;
}

async function generateInRoom(accuracy = 15) {
  await organiserContext.setGeolocation({ ...ROOM, accuracy });
  await organiser.goto(`/sessions/${sessionId}/qr`);
  await expect(organiser.getByText("This session has the location check on.")).toBeVisible();
  await organiser.getByRole("button", { name: "Generate QR code" }).click();
}

test.beforeEach(async ({ browser, request }) => {
  await reset(request);
  await addPerson(request, "olu@contoso.com");
  organiserContext = await browser.newContext({ ...devices["Pixel 7"], baseURL: BASE, permissions: ["geolocation"] });
  organiser = await organiserContext.newPage();
  await signIn(organiser, "olu@contoso.com", "Olu Owner");
  sessionId = (await createSession(organiser, { location_check: true })).id;
});

test.afterEach(async () => organiserContext.close());

test("an attendee 150 m away is recorded with Location passed", async ({ browser, request }) => {
  await generateInRoom();
  await expect(organiser.getByText("Valid until")).toBeVisible();
  await expect(organiser.getByText("Location check on")).toBeVisible();

  const phone = await (await phoneAt(browser, north(150))).newPage();
  await phone.goto(await qrLink(request, sessionId));
  await completeFakeSignIn(phone, "sam.lee@contoso.com", "Sam Lee");
  await expect(phone.getByText("This session checks that you are in the room.")).toBeVisible();
  await phone.getByRole("button", { name: "Share location and mark attendance" }).click();
  await expect(phone.getByText("Attendance recorded")).toBeVisible();

  await organiser.goto(`/sessions/${sessionId}`);
  await expect(organiser.getByRole("row").filter({ hasText: "Sam Lee" })).toContainText("Location passed");
});

test("an attendee 250 m away is refused", async ({ browser, request }) => {
  await generateInRoom();
  await expect(organiser.getByText("Valid until")).toBeVisible();
  const phone = await (await phoneAt(browser, north(250))).newPage();
  await signIn(phone, "sam.lee@contoso.com");
  await phone.goto(await qrLink(request, sessionId));
  await phone.getByRole("button", { name: "Share location and mark attendance" }).click();
  await expect(phone.getByRole("heading", { name: "Too far from the session" })).toBeVisible();
  await expect(phone.getByText("Attendance can only be marked within 200 m of the organiser.")).toBeVisible();
});

test("refusing location shows Location needed, then Try again works once allowed", async ({ browser, request }) => {
  await generateInRoom();
  await expect(organiser.getByText("Valid until")).toBeVisible();
  const context = await phoneAt(browser, null);
  const phone = await context.newPage();
  await signIn(phone, "sam.lee@contoso.com");
  await phone.goto(await qrLink(request, sessionId));
  await phone.getByRole("button", { name: "Share location and mark attendance" }).click();
  await expect(phone.getByRole("heading", { name: "Location needed" })).toBeVisible();
  await expect(phone.getByText("Tap Permissions (or Site settings) and turn on Location.")).toBeVisible();

  await context.grantPermissions(["geolocation"], { origin: BASE });
  await context.setGeolocation(north(20));
  await phone.getByRole("button", { name: "Try again" }).click();
  await expect(phone.getByText("Attendance recorded")).toBeVisible();
});

/**
 * A phone whose location setting is off. Tests cannot switch a real device setting, so the browser's
 * location call answers the way that phone's browser does: Android Chrome says "position unavailable"
 * (code 2); Safari on iPhone says "permission denied" (code 1). The site itself is allowed.
 */
async function phoneWithLocationOff(browser: import("@playwright/test").Browser, device: string, code: 1 | 2) {
  const context = await browser.newContext({
    ...devices[device], baseURL: BASE, permissions: ["geolocation"], geolocation: north(20),
  });
  await context.addInitScript((errorCode: number) => {
    const w = window as unknown as { deviceLocationOff: boolean };
    w.deviceLocationOff = true;
    const real = navigator.geolocation.getCurrentPosition.bind(navigator.geolocation);
    navigator.geolocation.getCurrentPosition = (ok, fail, options) => {
      if (!w.deviceLocationOff) return real(ok, fail, options);
      fail?.({ code: errorCode, message: "location off", PERMISSION_DENIED: 1, POSITION_UNAVAILABLE: 2, TIMEOUT: 3 } as GeolocationPositionError);
    };
  }, code);
  return context;
}

for (const { device, code, step } of [
  { device: "Pixel 7", code: 2 as const, step: "Tap Location to turn it on." },
  { device: "iPhone 15", code: 1 as const, step: "Turn on Location Services." },
]) {
  test(`${device} with location off is asked to turn it on, then Try again records`, async ({ browser, request }) => {
    await generateInRoom();
    await expect(organiser.getByText("Valid until")).toBeVisible();
    const phone = await (await phoneWithLocationOff(browser, device, code)).newPage();
    await signIn(phone, "sam.lee@contoso.com");
    await phone.goto(await qrLink(request, sessionId));
    await phone.getByRole("button", { name: "Share location and mark attendance" }).click();

    const help = phone.getByRole("alert");
    await expect(help.getByRole("heading", { name: "Turn on location" })).toBeVisible();
    await expect(help.getByRole("listitem").filter({ hasText: step })).toBeVisible();
    await expect(phone.getByText("Attendance recorded")).toHaveCount(0);

    await phone.evaluate(() => { (window as unknown as { deviceLocationOff: boolean }).deviceLocationOff = false; });
    await phone.getByRole("button", { name: "Try again" }).click();
    await expect(phone.getByText("Attendance recorded")).toBeVisible();
  });
}

test("an imprecise organiser location is refused and no code is made", async ({ request }) => {
  await generateInRoom(500);
  await expect(organiser.getByRole("heading", { name: "Cannot use your location" })).toBeVisible();
  await expect(organiser.getByText("Generate the code on a phone with location turned on")).toBeVisible();
  const body = await (await request.get(`/__test/qr-link?session_id=${sessionId}`)).json();
  expect(body.token).toBeNull();
});

test("no long-code warning when the location check is on", async () => {
  await organiser.goto(`/sessions/${sessionId}/qr`);
  await organiser.getByRole("radio", { name: "4 h", exact: true }).check();
  await expect(organiser.getByText("Codes that last over an hour are easier to pass on")).toBeHidden();
});
