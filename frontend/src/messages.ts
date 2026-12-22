// Wording for every server code (spec 4.4). Plain, short, no exclamation marks.
export type MessageText = { heading: string; text: string };

export const MESSAGES: Record<string, MessageText> = {
  expired: { heading: "This QR code has expired", text: "Ask the organiser to show a new one." },
  invalid: { heading: "This link does not work", text: "Scan the QR code again." },
  scan_timed_out: { heading: "Your scan has timed out", text: "Scan the QR code again." },
  no_scan: { heading: "Nothing to check in", text: "Scan the session's QR code to mark attendance." },
  location_required: {
    heading: "Location needed",
    text: "This session checks that you are in the room. Allow location access for this site, then try again.",
  },
  location_imprecise: {
    heading: "Location not precise enough",
    text: "Turn on precise location for your browser, then try again.",
  },
  out_of_range: {
    heading: "Too far from the session",
    text: "Attendance can only be marked within 200 m of the organiser.",
  },
  personal_account: {
    heading: "Use your work account",
    text: "Personal Microsoft accounts cannot be used. Sign in with the account you use for work.",
  },
  sign_in_failed: {
    heading: "Sign-in did not finish",
    text: "Try again. If your organisation must approve new apps, ask your IT team to approve QR Attendance.",
  },
  organiser_location: {
    heading: "Cannot use your location",
    text: "Generate the code on a phone with location turned on, or turn off the location check for this session.",
  },
  long_code: {
    heading: "",
    text: "Codes that last over an hour are easier to pass on to people who are not here. Consider turning on the location check.",
  },
  qr_expired: { heading: "This QR code has expired", text: "Generate a new one to keep taking attendance." },
  forbidden: { heading: "You cannot open this page", text: "Only the session's organiser and admins can see it." },
  not_found: { heading: "Not found", text: "This page or session does not exist. It may have been deleted." },
  network: { heading: "No connection", text: "The server could not be reached. Check your connection and try again." },
};

/** What to do when the attendee's location cannot be read, in steps for their phone. */
export function locationHelp(failure: "off" | "blocked", on: "ios" | "android" | "other"): MessageText & { steps: string[] } {
  if (on === "ios") {
    return {
      heading: "Turn on location",
      text: "This session checks that you are in the room, and your iPhone is not sharing its location.",
      steps: [
        "Open Settings, then Privacy & Security, then Location Services.",
        "Turn on Location Services.",
        "On the same screen, tap Safari Websites (or the browser you use) and choose While Using the App.",
        "Come back here and tap Try again. If you are asked, tap Allow.",
      ],
    };
  }
  if (failure === "off") {
    return {
      heading: "Turn on location",
      text: "This session checks that you are in the room, and your phone's location is off.",
      steps: on === "android"
        ? ["Swipe down from the top of the screen.", "Tap Location to turn it on.", "Come back here and tap Try again."]
        : ["Turn on location in your device's settings.", "Come back here and select Try again."],
    };
  }
  return {
    heading: "Location needed",
    text: "This session checks that you are in the room, and location is blocked for this site.",
    steps: on === "android"
      ? [
          "Tap the icon to the left of the web address.",
          "Tap Permissions (or Site settings) and turn on Location.",
          "Check that your phone's Location is on too.",
          "Tap Try again.",
        ]
      : ["Allow location for this site in your browser's site settings.", "Select Try again."],
  };
}

export function messageFor(code: string, fallback?: string): MessageText {
  return MESSAGES[code] ?? { heading: "Something went wrong", text: fallback ?? "Try again." };
}
