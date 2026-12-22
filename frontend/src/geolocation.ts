import type { Position } from "./api";

/** "off": the phone's location is off (or the browser may not use it). "blocked": this site was refused. */
export type LocationFailure = "off" | "blocked";
export type Platform = "ios" | "android" | "other";

export function platform(): Platform {
  const ua = navigator.userAgent;
  if (/iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1)) return "ios";
  if (/Android/.test(ua)) return "android";
  return "other";
}

async function sitePermission(): Promise<PermissionState | null> {
  try {
    return (await navigator.permissions.query({ name: "geolocation" })).state;
  } catch {
    return null;
  }
}

/**
 * Which problem to explain. A page cannot read the device setting, so this goes by the error:
 * - Android Chrome answers "position unavailable" (2) when location is off, or times out (3).
 * - Safari on iPhone answers "permission denied" (1) both when Location Services is off and when the
 *   site is blocked, so on iPhone the "off" steps cover both.
 * - "Permission denied" while the site is allowed means the device or browser refused.
 */
async function classify(code: number): Promise<LocationFailure> {
  if (code !== 1) return "off";
  if (platform() === "ios") return "off";
  return (await sitePermission()) === "granted" ? "off" : "blocked";
}

/** One fresh, high-accuracy reading (spec 3.6). Needs HTTPS or localhost. Rejects with a LocationFailure. */
export function getPosition(): Promise<Position> {
  return new Promise((resolve, reject) => {
    if (!("geolocation" in navigator)) {
      reject("off" satisfies LocationFailure);
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ latitude: p.coords.latitude, longitude: p.coords.longitude, accuracy_m: p.coords.accuracy }),
      (err) => void classify(err.code).then(reject),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 },
    );
  });
}
