import type { ReactNode } from "react";
import { Icon, type IconName } from "./Icon";

type Tone = "ok" | "bad" | "info" | "warn";
const ICONS: Record<Tone, IconName> = { ok: "check", bad: "cross", info: "info", warn: "warn" };

/** A tinted card with an icon, a short heading and a sentence or two. */
export function Message({ tone, heading, children, role }: {
  tone: Tone; heading: string; children?: ReactNode; role?: "status" | "alert";
}) {
  return (
    <div className={`msg msg-${tone}`} role={role ?? (tone === "bad" ? "alert" : "status")}>
      <div className="msg-head">
        <span className="msg-icon"><Icon name={ICONS[tone]} /></span>
        <h2 style={{ font: "inherit" }}>{heading}</h2>
      </div>
      {children && <div className="stack-8">{children}</div>}
    </div>
  );
}

/** Smaller inline message for warnings inside forms. */
export function Note({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <div className={`msg msg-${tone} msg-compact`} role={tone === "bad" ? "alert" : "status"}>
      <Icon name={ICONS[tone]} />
      <div>{children}</div>
    </div>
  );
}
