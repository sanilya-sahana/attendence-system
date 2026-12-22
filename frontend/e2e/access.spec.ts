import { expect, test } from "@playwright/test";
import { addPerson, createSession, desktopContext, organiserPage, reset, signIn } from "./helpers";

test.beforeEach(async ({ request }) => reset(request));

test("other organisers and attendees cannot open someone else's session", async ({ browser, request }) => {
  const owner = await organiserPage(browser, request);
  const { id } = await createSession(owner, { title: "Private session" });

  await addPerson(request, "omar@contoso.com");
  const other = await (await desktopContext(browser)).newPage();
  await signIn(other, "omar@contoso.com");
  for (const path of [`/sessions/${id}`, `/sessions/${id}/qr`, `/sessions/${id}/edit`]) {
    await other.goto(path);
    await expect(other.getByRole("heading", { name: "You cannot open this page" })).toBeVisible();
    await expect(other.getByText("Private session")).toHaveCount(0);
  }

  const attendee = await (await desktopContext(browser)).newPage();
  await signIn(attendee, "alice@fabrikam.com");
  await attendee.goto(`/sessions/${id}`);
  await expect(attendee.getByRole("heading", { name: "You cannot open this page" })).toBeVisible();
  await attendee.goto("/sessions");
  await expect(attendee.getByText("This page is for organisers.")).toBeVisible();
  await attendee.goto("/admin/people");
  await expect(attendee.getByText("This page is for admins.")).toBeVisible();
});
