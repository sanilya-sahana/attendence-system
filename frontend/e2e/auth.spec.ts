import { expect, test } from "@playwright/test";
import { addPerson, completeFakeSignIn, reset, signIn } from "./helpers";

test.beforeEach(async ({ request }) => reset(request));

test("an attendee signs in and lands on My attendance", async ({ page }) => {
  await signIn(page, "alice@fabrikam.com", "Alice Attendee");
  await expect(page).toHaveURL(/\/my-attendance$/);
  await expect(page.getByText("Signed in as")).toContainText("Alice Attendee, Fabrikam Inc");
});

test("an organiser lands on Sessions", async ({ page, request }) => {
  await addPerson(request, "olu@contoso.com");
  await signIn(page, "olu@contoso.com", "Olu Owner");
  await expect(page).toHaveURL(/\/sessions$/);
});

test("a personal account is refused", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Sign in with Microsoft" }).click();
  await completeFakeSignIn(page, "pat@outlook.com");
  await expect(page.getByRole("heading", { name: "Use your work account" })).toBeVisible();
  await expect(page.getByText("Personal Microsoft accounts cannot be used.")).toBeVisible();
});

test("cancelling at Microsoft shows that sign-in did not finish", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Sign in with Microsoft" }).click();
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByRole("heading", { name: "Sign-in did not finish" })).toBeVisible();
});

test("sign out returns to the sign-in screen", async ({ page }) => {
  await signIn(page, "alice@fabrikam.com");
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("link", { name: "Sign in with Microsoft" })).toBeVisible();
  await page.goto("/my-attendance");
  await expect(page.getByRole("heading", { name: /Fake Microsoft sign-in/ })).toBeVisible();
});
