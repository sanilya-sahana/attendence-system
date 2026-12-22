import type { ReactNode } from "react";
import { Icon, type IconName } from "./Icon";

const KINDS = {
  scanned: { cls: "tag-green", icon: "check", label: "Scanned" },
  manual: { cls: "tag-marigold", icon: "pencil", label: "Added manually" },
  not_on_list: { cls: "tag-coral", icon: "diamond", label: "Not on list" },
  location: { cls: "tag-info", icon: "pin", label: "Location passed" },
  missing: { cls: "tag-alert", icon: "cross", label: "Missing" },
  removed: { cls: "tag-removed", icon: "return", label: "Removed" },
  live: { cls: "tag-green", icon: "qr", label: "QR code live" },
  location_on: { cls: "tag-info", icon: "pin", label: "Location check on" },
} as const satisfies Record<string, { cls: string; icon: IconName; label: string }>;

/** A pill with a tint, an icon and a word: status is never shown by colour alone. */
export function Tag({ kind, children }: { kind: keyof typeof KINDS; children?: ReactNode }) {
  const k = KINDS[kind];
  return (
    <span className={`tag ${k.cls}`}>
      <Icon name={k.icon} />
      {children ?? k.label}
    </span>
  );
}
