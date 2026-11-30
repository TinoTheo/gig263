# Design spec

**Status:** approved by Trai on 2026-11-30, with two changes: the colour palette will be revisited later (the tokens below are provisional), and navigation uses an Instagram-style bottom tab bar. Mock-up: `design/mockup.html`.

Reference: dzokafest.com, captured 2026-11-30 into `design/reference/`. The site's own photos were blocked in that capture, so the screenshots show layout, type and colour but not imagery.

## What the reference does well (the mood we keep)

Measured from the live page:

- **Near-black canvas** (`#000`) with a slow, deep teal wash behind sections. No white pages.
- **Warm cream text** (`#FFF6DC`) instead of pure white, so the page feels like night-time, not a dashboard.
- **One hot accent** (amber `#FFBF4D`), used sparingly: the primary button, small labels, one italic word per headline. Nothing else is coloured.
- **Three-voice typography:**
  - a heavy, tight, uppercase display face (Archivo Black, letter-spacing about −0.06em) for headlines and names
  - an italic serif for one accent phrase ("STARTS *here.*", "SIX NAMES. *One field.*")
  - a quiet sans (DM Sans) for body text and tiny, tracked uppercase labels (11px, weight 800, +0.1em)
- **Square corners everywhere.** Buttons are flat rectangles with a `↗` arrow. There are no pills.
- **Hairline rules** (1px at about 15% cream) separate rows and info cells, instead of cards with shadows.
- A full-width **accent info band** carries date · venue · city, separated by small diamonds.
- Numbered items (`01`, `02`) and big figures (the countdown) give rhythm.

## What we change to make it ours

Gig263 is a listings app, not a one-event poster. People scan many events quickly, so:

| | Dzoka Fest | Gig263 |
|---|---|---|
| Accent | Amber `#FFBF4D` | **Ember** `#FF6B2C`: braai fire and late nights; it also stands out on WhatsApp's dark mode |
| Background wash | Teal | **Msasa green-black** `#0E1512` → `#0A0A09`; a nod to the bush at night, not a copy of the teal |
| Display face | Archivo Black (wide) | **Anton** (condensed). Long event titles ("Bulawayo Jazz & Braai Sundowner") fit two lines on a 360px phone instead of four |
| Serif accent | Walnut italic | **Instrument Serif** italic |
| Body | DM Sans | **Instrument Sans** (pairs with the serif and has tabular figures for times and prices) |
| Hero | Single huge headline | Short headline ("WHAT'S ON *tonight.*"), then straight into the list. Events above the fold on a phone |
| Unit of content | Artist card | **Event row**: date column, title, meta, poster thumbnail |

All three fonts are free (OFL licence), self-hosted as Latin-subset `woff2` with `font-display: swap`, about 60 KB in total. There are no Google Fonts requests at runtime.

## Tokens

```css
:root {
  /* colour */
  --ink:        #0A0A09;   /* page */
  --ink-2:      #0E1512;   /* raised sections, wash end */
  --line:       rgb(244 237 224 / .14);
  --bone:       #F4EDE0;   /* primary text */
  --bone-2:     rgb(244 237 224 / .72);  /* secondary text */
  --bone-3:     rgb(244 237 224 / .6);   /* meta: 6.4:1 on --ink */
  --ember:      #FF6B2C;   /* accent: primary action, labels, one word per headline */
  --ember-ink:  #0A0A09;   /* text on ember */
  --focus:      #FFD8C2;

  /* type */
  --f-display: "Anton", "Arial Narrow", sans-serif;
  --f-serif:   "Instrument Serif", Georgia, serif;
  --f-sans:    "Instrument Sans", system-ui, sans-serif;
  --t-label: .6875rem;     /* 11px, uppercase, 800, +.12em */
  --t-body:  1rem;
  --t-title: clamp(1.5rem, 6vw, 2.25rem);   /* event row title */
  --t-hero:  clamp(3rem, 15vw, 7rem);

  /* space (4px base) */
  --s-1: .25rem; --s-2: .5rem; --s-3: .75rem; --s-4: 1rem;
  --s-6: 1.5rem; --s-8: 2rem; --s-12: 3rem; --s-16: 4rem;
  --gutter: 1rem;          /* phone; 2rem ≥ 768px */
  --radius: 0;
}
```

There is no light theme for v1. The product is dark-first by design.

## Components

**Header.** The wordmark (Anton, uppercase) is on the left. Inner pages put a "← back" link on the left and the wordmark on the right. It's sticky, `--ink` at 92% opacity with a hairline bottom border. Main navigation lives in the tab bar, not the header.

**Bottom tab bar** (Instagram style, on every public page):
- Fixed to the bottom of the screen, `--ink` background, hairline top border, padded by `env(safe-area-inset-bottom)` for phones with a home indicator.
- Five equal slots, **icons only** (no text labels), each at least 44px tall: Home `/` · Search · **List your event** `/submit/` (a square "+") · Tonight `/?when=tonight` · Cities `/c/`.
- 26px line icons in inline SVG, 1.8px stroke, square or rounded joins to match. Inactive icons use `--bone-2`. The current page's icon turns `--bone` and becomes **filled**, as Instagram does. No ember in the bar, so posters stay the loudest thing.
- Each link has an `aria-label` and `title`, and the current one has `aria-current="page"`.
- Plain links, so the bar works without JS. Search goes to `/?focus=search`, which puts the cursor in the search box; with JS it just scrolls there and focuses it.
- Cities goes to a simple `/c/` page listing the active cities.
- Pages add bottom padding equal to the bar's height, so it never covers content.

**Time tabs.** Tonight · Weekend · 7 days · Festive · NYE. These are uppercase tracked labels in a horizontal scroll row, each with a 44px tap height. The active tab gets cream text and a 2px ember underline; inactive tabs use `--bone-3`. They are plain links (`?when=tonight`), so they work without JS; HTMX swaps the list when JS is available.

**Filters.** City and category are two native `<select>` elements, restyled flat with a hairline border, square corners and a chevron. Search is a full-width input with the same style. There are no chips.

**Event row** (the core unit of the feed):

```
┌──────────────────────────────────────────────┐
│ SAT      AFRO NIGHT AT THE                    ┌─────┐ │
│ 19       BOX                                  │poster│ │
│ DEC      CLUB NIGHTS · 22:00                  │ 4:5 │ │
│          The Box, Avondale · Harare · US$10   └─────┘ │
├──────────────────────────────────────────────┤ ← hairline
```

- Date column: weekday in the label style (ember), day number in Anton at 2.5rem, month as a label.
- Title in Anton uppercase, at most 3 lines.
- Category and time as labels; venue, area, city and price in `--bone-2`.
- A 4:5 poster thumbnail on the right (88px wide on phones, lazy-loaded, with explicit width and height). If there's no poster, the category name shows in the serif italic on `--ink-2`.
- The whole row is one link.

**Featured event** (top of the feed, at most one): a full-bleed poster with a dark gradient at the bottom only, and the title in the hero type with one serif word. Below it sits the ember info band (`SAT 19 DEC ◆ THE BOX ◆ HARARE`), borrowed directly from the reference's best idea.

**Event page.**
- Full-bleed poster at the top (4:5 on phones, side by side with the text on desktop).
- Ember label for the category, then the Anton title.
- An info grid of three hairline cells, as in the reference: When · Where · Entry.
- The action stack is full-width square buttons, 52px tall:
  1. **Share on WhatsApp** (primary, ember)
  2. Get tickets ↗ (outline, only if a link exists)
  3. Directions ↗ and Add to calendar (outline, side by side)
- Then the description and the organiser's name.

**Buttons.** Square, uppercase labels at weight 800, with a `↗` on anything that leaves the site. Primary buttons are ember with ink text. Secondary buttons have a 1px bone border and bone text. Hover and focus inverts them.

**Submit form.** One column, with labels above the fields. Fields are grouped under numbered section headers in the reference's `01 · THE EVENT`, `02 · WHERE`, `03 · YOU` style. The submit button is large and ember. The aim is under 2 minutes on a phone.

**Empty state.** Serif italic: "*Nothing listed for tonight yet.*" with a link to "This weekend".

## Imagery

Posters carry the colour; the interface stays quiet. Organisers upload whatever poster they have, so thumbnails are cropped to 4:5, centred, never stretched. There are no stock photos and no decorative illustrations.

## Motion

Almost none. Tab and list swaps fade over 120ms. Every animation respects `prefers-reduced-motion`. There are no parallax effects, countdown tickers or star fields.

## Accessibility and performance

- Allow pinch-zoom: no `maximum-scale` or `user-scalable=no` (the reference site blocks zoom; we don't).
- Tap targets of at least 44px, and a visible 2px `--focus` outline with an offset.
- Text contrast of at least 4.5:1. `--bone-3` on `--ink` measures 6.4:1, `--bone-2` 8.9:1, and ink on ember 7.0:1.
- The feed's first screen is server-rendered, with no render-blocking JS. HTMX (about 14 KB gzipped) loads with `defer`.
- CSS is inline-critical or a single file under 15 KB. The page target is under 150 KB before posters.

## Approval checklist for Trai

- [ ] Ember accent (instead of the reference's amber)
- [ ] Anton condensed display face (instead of a wide one)
- [ ] The event-row layout above
- [ ] The info band and the three-cell info grid borrowed from the reference
