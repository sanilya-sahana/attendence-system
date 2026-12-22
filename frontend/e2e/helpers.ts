import { expect, type APIRequestContext, type Browser, type BrowserContext, type Page, devices } from "@playwright/test";

export const BASE = "http://localhost:8001";
const ORIGIN = { Origin: BASE };

export async function reset(request: APIRequestContext) {
  expect((await request.post("/__test/reset")).ok()).toBeTruthy();
}

export async function advanceClock(request: APIRequestContext, minutes: number) {
  expect((await request.post(`/__test/advance?minutes=${minutes}`)).ok()).toBeTruthy();
}

export async function addPerson(request: APIRequestContext, email: string, role: "organiser" | "admin" = "organiser") {
  expect((await request.post(`/__test/people?email=${encodeURIComponent(email)}&role=${role}`)).ok()).toBeTruthy();
}

export async function qrLink(request: APIRequestContext, sessionId: number): Promise<string> {
  const body = await (await request.get(`/__test/qr-link?session_id=${sessionId}`)).json();
  return body.link ?? `${BASE}/s/${body.token}`;
}

/** Fill in the fake Microsoft sign-in page that the app redirected to. */
export async function completeFakeSignIn(page: Page, email: string, name?: string) {
  await expect(page.getByRole("heading", { name: /Fake Microsoft sign-in/ })).toBeVisible();
  await page.getByLabel("Email").fill(email);
  if (name) await page.getByLabel("Name").fill(name);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
}

/** Sign in from the start page. */
export async function signIn(page: Page, email: string, name?: string) {
  await page.goto("/");
  await page.getByRole("link", { name: "Sign in with Microsoft" }).click();
  await completeFakeSignIn(page, email, name);
  await page.waitForURL((url) => !url.pathname.startsWith("/auth") && !url.pathname.startsWith("/__fake"));
}

export async function phoneContext(browser: Browser): Promise<BrowserContext> {
  return browser.newContext({ ...devices["Pixel 7"], baseURL: BASE });
}

export async function desktopContext(browser: Browser): Promise<BrowserContext> {
  return browser.newContext({ ...devices["Desktop Chrome"], baseURL: BASE });
}

export type NewSession = {
  title?: string; starts_at?: string; ends_at?: string; time_zone?: string; location_check?: boolean;
};

/** Create a session through the API as the signed-in organiser of this page. */
export async function createSession(page: Page, overrides: NewSession = {}): Promise<{ id: number; title: string }> {
  const data = {
    title: "Quarterly safety briefing", starts_at: "2030-01-15T09:00", ends_at: "2030-01-15T10:30",
    time_zone: "Europe/London", location_check: false, ...overrides,
  };
  const response = await page.request.post("/api/sessions", { data, headers: ORIGIN });
  expect(response.status(), await response.text()).toBe(201);
  return response.json();
}

export async function generateQr(page: Page, sessionId: number, body: Record<string, unknown> = { minutes: 10 }) {
  const response = await page.request.post(`/api/sessions/${sessionId}/qr`, { data: body, headers: ORIGIN });
  expect(response.status(), await response.text()).toBe(201);
  return response.json();
}

export async function organiserPage(browser: Browser, request: APIRequestContext, email = "olu@contoso.com", name = "Olu Owner") {
  await addPerson(request, email);
  const context = await desktopContext(browser);
  const page = await context.newPage();
  await signIn(page, email, name);
  return page;
}
