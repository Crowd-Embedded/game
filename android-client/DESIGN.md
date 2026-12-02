---
name: Crowd Lunch (Android Player)
description: The one-handed Player controller for the Crowd Lunch race game, sharing the spectator display's arcade world.
colors:
  ground: "#0B0F14"
  surface: "#141B23"
  surface-raised: "#1D2733"
  surface-container: "#1A222C"
  ink: "#EEF4FA"
  ink-dim: "#A8B8C6"
  primary: "#00FF88"
  primary-container: "#00391D"
  primary-ink: "#6BFFB2"
  secondary: "#00CCFF"
  secondary-container: "#004A5C"
  tertiary: "#FFCC00"
  tertiary-container: "#4A3A00"
  error: "#FF4D5E"
  error-container: "#4A0E16"
  code-plate-ground: "#0B0F14"
  code-plate-code: "#00CCFF"
  ground-light: "#F4F7F9"
  ink-light: "#101820"
  primary-light: "#00694A"
  ink-variant-light: "#46565F"
typography:
  display:
    fontFamily: "Press Start 2P, monospace"
    fontSize: "2.5rem"
    fontWeight: 400
    lineHeight: 1.2
    letterSpacing: "0.06em"
  headline:
    fontFamily: "Press Start 2P, monospace"
    fontSize: "1.625rem"
    fontWeight: 400
    lineHeight: 1.2
    letterSpacing: "0.12em"
  title:
    fontFamily: "Roboto, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 500
    lineHeight: 1.35
  body:
    fontFamily: "Roboto, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Press Start 2P, monospace"
    fontSize: "0.625rem"
    fontWeight: 400
    lineHeight: 1.3
    letterSpacing: "0.12em"
rounded:
  xs: "6px"
  sm: "10px"
  md: "14px"
  lg: "20px"
  xl: "28px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "20px"
  2xl: "24px"
  3xl: "32px"
  4xl: "48px"
  5xl: "56px"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "#00210F"
    rounded: "{rounded.md}"
    height: "56px"
  button-stop:
    backgroundColor: "transparent"
    textColor: "{colors.ink-dim}"
    rounded: "{rounded.md}"
    height: "48px"
  action-surface:
    backgroundColor: "{colors.primary-container}"
    textColor: "{colors.primary-ink}"
    rounded: "{rounded.xl}"
  action-surface-pressed:
    backgroundColor: "{colors.primary}"
    textColor: "#00210F"
    rounded: "{rounded.xl}"
  code-plate:
    backgroundColor: "{colors.code-plate-ground}"
    textColor: "{colors.code-plate-code}"
    rounded: "{rounded.md}"
    height: "78px"
  boost-chip:
    backgroundColor: "{colors.secondary-container}"
    textColor: "{colors.secondary}"
    rounded: "{rounded.sm}"
    height: "48px"
---

# Design System: Crowd Lunch (Android Player)

## Overview

**Creative North Star: "The Pit Wall"**

The phone is the Player's pit wall: a single-purpose controller that borrows its
identity from the spectator display hanging in the room, not from Android's
defaults. Dark ground, neon green for the one action the thumb ever performs,
cyan for the Game Code that both surfaces show, amber for waiting and
countdown, red for elimination. The phone and the display are two halves of one
Game Session, and the Game Code is the shared word between them. Because the
room is bright and phones are one-handed, light mode is a first-class counterpart
rather than a quick invert, and the Game Code is always rendered on its dark
plate in both themes.

**Key Characteristics:**

- Dark-first, but both schemes are designed and tested.
- One action per screen; the Jump surface fills the lower two-thirds.
- The Game Code is the bridge to the room display.
- The system voice (Press Start 2P) speaks only for the game: the Game Code,
  the Game State, Jump, countdowns.
- Android's voice (Roboto) speaks for everything else: fields, labels, copy.
- No shadows. Depth is tonal and through the neon border that lights up under
  the thumb.
- Dynamic Color is intentionally not used: the arcade world is specific.

## Colors

The display's palette, carried onto the phone so a Player can tell at a glance
that the two surfaces belong to the same Game Session.

### Primary

- **Neon Green** (#00FF88): Jump, the live state, and the connected state. It
  is the only colour that means "act now", and it is the only thing that lights
  up under the thumb.
- **Deep Green Panel** (#00391D): the Jump surface at rest, a dark stage that
  reads as live without flooding the screen.
- **Bright Green Ink** (#6BFFB2): the label on the resting Jump surface and the
  finished state.

### Secondary

- **Electric Cyan** (#00CCFF): the Game Code on its plate and the Boost charge.
  The code is cyan on the display too, so the same four letters look the same in
  both hands.
- **Deep Cyan** (#004A5C): the Boost chip background.

### Tertiary

- **Signal Amber** (#FFCC00): waiting, countdown, and time pressure. It is the
  colour of "not yet".

### Neutral

- **Ground** (#0B0F14): the root background, shared with the display.
- **Surface** (#141B23): cards, containers, fields.
- **Surface Raised** (#1D2733): inputs and elevated containers.
- **Surface Container** (#1A222C): the action surface at rest during non-playing
  states.
- **Ink** (#EEF4FA): primary text.
- **Ink Dim** (#A8B8C6): secondary text, labels, supporting copy.
- **Error Red** (#FF4D5E): elimination, failure, and the unreachable-host
  problem.
- **Error Container** (#4A0E16): the eliminated surface.

### Named Rules

**The One Voice Rule.** Neon green is used for exactly one thing on any screen:
the action that matters right now. If a second element is green, one of them is
wrong.

**The Shared Code Rule.** The Game Code is always cyan pixel type on the dark
ground, in every theme, on both the phone and the display. It is the one object
the two surfaces share.

**The No-Dynamic-Color Rule.** Material You derivation is disabled. The arcade
world is specific and must not be rewritten by the wallpaper.

## Typography

**Display Font:** Press Start 2P (with monospace fallback)
**Body Font:** Roboto (system face)
**Label/Mono Font:** Press Start 2P for the game's voice only

**Character:** A deliberate split. The game speaks in pixels; Android speaks in
prose. Press Start 2P carries the Game Code, the Game State, Jump, and
countdowns, where its square grid reads as the game's own language. Roboto
carries everything else, so fields, labels, and copy read as native Android and
remain legible at every font scale.

### Hierarchy

- **Display** (400, 2.5rem, 1.2): the Game Code plate's letters and the
  countdown digit. Used at 26sp and 88sp respectively.
- **Headline** (400, 1.625rem, 1.2): Jump and the surface state words.
- **Title** (500, 1.25rem, 1.35): field labels, section headings, and primary
  button labels.
- **Body** (400, 1rem, 1.5): supporting copy, hints, problem detail.
- **Label** (400, 0.625rem, 1.3, 0.12em tracking): state words on the plate
  and the Game Code label.

### Named Rules

**The Two-Voice Rule.** Press Start 2P never appears in a sentence and never
appears below 10sp. If a string is longer than a word, it is Roboto.

**The sp Rule.** Every size is in sp. The app follows the system font-size
setting, and the Jump surface, the plate, and the fields all grow together.

## Layout

The app is one screen with two modes. Landing is a single centred block: the
wordmark, the tagline, two fields, the autojoin switch, and the Join button.
The block sits in the vertical centre so the bottom third of the screen stays
clear for the keyboard and for the thumb. The controller is a top-down stack:
HUD, Game Code plate, a reserved banner slot, then the Jump surface filling
everything that remains.

Touch targets are at least 48dp with 8dp between them. Safe-area and IME
insets are applied to the root, so nothing hides behind the status bar, the
navigation bar, or the keyboard. The screen stays awake while a session is
attached.

## Elevation & Depth

There are no shadows. Depth is tonal: the ground is the darkest surface, and
each raised surface is a lighter or tinted step. The Jump surface announces
itself with a 1.5dp neon border that fills with colour under the thumb, which
is the only motion moment in the controller. Tonal elevation follows Material's
standard levels (surface, surface-container, surface-container-high).

### Named Rules

**The Flat-By-Default Rule.** Surfaces are flat at rest. The only movement is
the Jump surface's press: scale to 0.982 and a fill swap from deep green to
neon green, in 220ms. No other element animates, and everything is instant when
the system's remove-animations setting is on.

## Shapes

The form language is rounded rectangles with generous corners: 6dp for chips and
switches, 10dp for small controls, 14dp for buttons and fields, 20dp for the
action surface's inner elements, 28dp for the Jump surface itself. The Game Code
plate is 14dp. Borders are 1dp in outline colour, or 1.5dp neon on the live Jump
surface. No hard offsets, no glass, no blur.

## Components

### Button (Join)

- **Shape:** 14dp radius.
- **Primary:** full-width, 56dp tall, neon green fill with near-black text.
- **Stop:** text button, 48dp tall, ink-dim text, top-right of the controller.

### Action Surface (Jump)

- **Shape:** 28dp radius, full-width, fills the remaining controller height.
- **Resting (playing):** deep green panel with a 1.5dp neon border and neon
  pixel "JUMP".
- **Pressed:** the panel floods to neon green and the label goes near-black,
  with a 0.982 scale and a haptic.
- **Disabled (waiting, countdown, ended, eliminated):** a slate panel with the
  state word and a one-line explanation. When a race has ended, the panel shows
  the winner, the next-race countdown and the ready count; with autojoin off it
  carries the Race again button and the seconds left in the result window.
- **Boost chip:** floats in the top-right corner, cyan container, only while a
  charge is held. It never shifts the surface below it.

### Code Plate

- **Shape:** 14dp radius, always dark, always cyan pixel code, in every theme.
- **Contents:** the Game Code, the Game State word, and the Player count.

### Input Field

- **Style:** outlined, 14dp radius, Roboto.
- **Focus:** the brand green outline.
- **Error:** red outline with a problem block below the button.

### Switch (Autojoin)

- **Style:** Material switch, the row is the whole touch target (48dp+).

### Connection Pill

- **Style:** an 8dp dot plus a word. Green for live, amber for connecting, red
  for lost. Hidden while a finished race is waiting for the next session.

### Problem Block

- **Style:** a red dot, a title in red, a detail in ink-dim, and an action
  button when recovery is possible. Never a dialog.

## Do's and Don'ts

### Do:

- **Do** keep Jump green and only green. Its rarity is the point.
- **Do** render the Game Code on the dark plate in both themes.
- **Do** use Press Start 2P only for the Game Code, the Game State, Jump, and
  countdowns.
- **Do** honour the system font-size setting, the dark/light choice, and the
  remove-animations setting.
- **Do** keep every touch target at least 48dp.
- **Do** show the truth of the session: Game State, connection, and whether the
  Player can still win, including when something fails.

### Don't:

- **Don't** use Dynamic Color. The arcade world is specific.
- **Don't** show race progress or standings on the phone. That is an open
  decision and today the phone is a controller, not a view of the Track.
- **Don't** edit the name or host while connected.
- **Don't** add a second FAB, a modal for leaving, or a toast for transient
  feedback.
- **Don't** round the Join button into a pill. The 14dp radius is the shape.
- **Don't** translate the game's vocabulary: Game Session, Track, Finish Line,
  Jump, Eliminated, Player, Spectator, Game Code, Game State. Never round/match,
  course, goal, hop, out, user, viewer, room code.
