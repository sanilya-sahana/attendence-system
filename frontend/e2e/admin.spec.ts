import { expect, test } from "@playwright/test";
import { createSession, desktopContext, reset, signIn } from "./helpers";

test.beforeEach(async ({ request }) => reset(request));

test("an admin adds an organiser, who signs in, works, and loses the role when removed", async ({ page, browser }) => {
  await signIn(page, "admin@contoso.com", "Ada Admin");
  await page.getByRole("link", { name: "People" }).click();
  const admins = page.getByRole("list", { name: "Admins" });
  await expect(admins).toContainText("admin@contoso.com");
  await expect(admins).toContainText("Set in the server configuration");
  await expect(admins.getByRole("button", { name: /Remove/ })).toHaveCount(0);

  await page.getByLabel("Work email").fill("olu@contoso.com");
  await page.getByRole("button", { name: "Add person" }).click();
  const organisers = page.getByRole("list", { name: "Organisers" });
  await expect(organisers).toContainText("olu@contoso.com");
  await expect(organisers).toContainText("Waiting for first sign-in");

  const olu = await (await desktopContext(browser)).newPage();
  await signIn(olu, "olu@contoso.com", "Olu Owner");
  await expect(olu).toHaveURL(/\/sessions$/);
  await createSession(olu, { title: "Olu's session" });

  await page.reload();
  await expect(organisers).toContainText("Olu Owner, Contoso Ltd");

  await organisers.getByRole("button", { name: "Remove olu@contoso.com as organiser" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Remove" }).click();
  await expect(page.getByText("olu@contoso.com is no longer an organiser.")).toBeVisible();

  await olu.reload();
  await expect(olu.getByText("This page is for organisers.")).toBeVisible();

  // The session stays, and the admin can still open it.
  await page.getByRole("link", { name: "Sessions" }).click();
  await page.getByRole("button", { name: "All sessions" }).click();
  await page.getByRole("link", { name: /Olu's session/ }).click();
  await expect(page.getByRole("heading", { name: "Olu's session" })).toBeVisible();
});

test("adding the same person twice is refused", async ({ page }) => {
  await signIn(page, "admin@contoso.com");
  await page.goto("/admin/people");
  await page.getByLabel("Work email").fill("olu@contoso.com");
  await page.getByRole("button", { name: "Add person" }).click();
  await expect(page.getByText("olu@contoso.com added as organiser.")).toBeVisible();
  await page.getByLabel("Work email").fill("olu@contoso.com");
  await page.getByRole("button", { name: "Add person" }).click();
  await expect(page.getByText("olu@contoso.com is already an organiser.")).toBeVisible();
});

test("the Mine and All switch shows other organisers' sessions to admins", async ({ page, browser, request }) => {
  const { addPerson } = await import("./helpers");
  await addPerson(request, "olu@contoso.com");
  const olu = await (await desktopContext(browser)).newPage();
  await signIn(olu, "olu@contoso.com", "Olu Owner");
  await createSession(olu, { title: "Owned by Olu" });

  await signIn(page, "admin@contoso.com", "Ada Admin");
  await expect(page.getByRole("button", { name: "My sessions" })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByText("Owned by Olu")).toHaveCount(0);
  await page.getByRole("button", { name: "All sessions" }).click();
  await expect(page.getByRole("link", { name: /Owned by Olu/ })).toContainText("Olu Owner");
});
