import { useEffect, type ReactNode } from "react";
import { signInUrl } from "../api";
import { useMe } from "../me";
import { Message } from "./Message";
import { MESSAGES } from "../messages";

/** Sends signed-out people to sign-in, and shows a refusal to those without the role. */
export function Guard({ role, children }: { role?: "organiser" | "admin"; children: ReactNode }) {
  const { me, loading } = useMe();
  useEffect(() => {
    if (!loading && !me) window.location.assign(signInUrl());
  }, [loading, me]);
  if (loading || !me) return null;
  const allowed = !role || (role === "admin" ? me.is_admin : me.is_organiser);
  if (!allowed) {
    return (
      <main className="wrap wrap-narrow">
        <Message tone="bad" heading={MESSAGES.forbidden.heading}>
          <p>This page is for {role === "admin" ? "admins" : "organisers"}.</p>
        </Message>
      </main>
    );
  }
  return <>{children}</>;
}
