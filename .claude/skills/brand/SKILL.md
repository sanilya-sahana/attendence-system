---
name: brand
description: Accountable's fonts, colors and tone. Use for any UI work.
---

# Brand: QR Attendance

Design system adapted from github.com/ed-donner/accountable (docs/BRAND.md).

## Fonts (Google Fonts)
| Use | Font |
|---|---|
| Headings, body | Instrument Sans |
| Taglines, quotes | Instrument Serif |
| Code, numbers, IDs | JetBrains Mono |

## Colours
| Role | Name | Hex | Text on it |
|---|---|---|---|
| Primary | Sea Green | #06D6A0 | Midnight |
| Secondary | Marigold | #FFC145 | Midnight |
| Tertiary | Coral | #F78C6B | Midnight |
| Information | Cerulean | #118AB2 | White, large bold text only (19 px bold or larger) |
| Alert, highlight | Raspberry | #EF476F | White, large bold text only (19 px bold or larger) |

Body ink is Midnight #073B4C in light mode and Sea Mist #CDD8DB in dark mode.
For items shown together (e.g. chart series), use colours in the table's order.

## Surfaces
- Light: page #F0F4F5, white cards
- Dark: page #04232E, black cards
- Cards have rounded corners and no outline.

## Accessible shades
The five colours above fail WCAG AA (4.5:1) as small text, and white on Cerulean (3.96:1) or Raspberry (3.62:1) passes only as large text. Use these shades instead. Agreed 21 December 2026.

| Colour | Small text, light | Small text, dark | Tint, light | Tint, dark |
|---|---|---|---|---|
| Sea Green | #047F5F | #38DEB3 | #D2F8EE | #012F23 |
| Marigold | #986500 | #FFD278 | #FFF4DE | #382A0F |
| Coral | #CD390B | #F9A388 | #FEEAE4 | #361F18 |
| Cerulean | #0F789B | #25B9EA | #D4EAF1 | #041E27 |
| Raspberry | #DB1343 | #F26D8C | #FCDEE5 | #351018 |

- Small text in a brand colour, such as links, error text or an icon beside text, uses the darker shade on light and the lighter shade on dark. Each one reaches at least 4.5:1 on the page and card colours of its mode.
- Tags, banners and messages use a tint as the background, with body ink text, never coloured text. Body ink on any tint is at least 9.5:1.
- Full-strength colours are for fills behind Midnight text (Sea Green, Marigold, Coral) or behind large bold white text (Cerulean, Raspberry), and for icons.

## Avoid
- One-sided panel borders and thin lines across the top of a page
- Heavy use of gradients

## Tone
- Plain business English, short labels, no jargon or exclamation marks
- Everyday wording, without slogans or formulaic AI phrasing
- Show dates and times with the time zone

## Layout and accessibility
- Mobile first, one main action per screen
- Never signal status by colour alone