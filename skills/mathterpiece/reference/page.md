# Put a figure on a page

## What the commands write

| Command | What you get |
|---|---|
| `mtp check wave.mtp` | the first error, with its line and column, or `no errors`. No file |
| `mtp build wave.mtp` | the folder `build_wave/` with `index.html`, `wave.mtpc` and `mathterpiece.js` |
| `mtp serve wave.mtp` | the same page at an address, which reloads each time that the file is saved. Stop it when you are done |
| `mtp compile wave.mtp` | only `wave.mtpc`, next to the source |
| `mtp fmt wave.mtp` | the source with its lines indented in the usual way |

`build_wave/index.html` opens as a file, with no server. It has every component of the figure, each
with the line of HTML that places it. It is for you: the author's page is another one.

## The author's page

A page needs the runtime once, one `<mtp-model>` for each figure, and an element for each component.
A component is a canvas, a readout, a display or a control. The tag is `mtp-` and the head of the
declaration, and `name` is the name in the source:

```html
<script type="module" src="mathterpiece.js"></script>

<mtp-model id="wave" src="wave.mtpc"></mtp-model>
<mtp-canvas model="wave" name="v" role="img"
    aria-label="The graph of a sine curve, whose height and length the reader changes."
    style="display: block; max-width: 480px"></mtp-canvas>
<p>Move the slider <mtp-slider model="wave" name="height"></mtp-slider> until the curve
touches the line. It is now <mtp-readout model="wave" name="now"></mtp-readout> high.</p>
```

- Take `mathterpiece.js` and the `.mtpc` from the same `build_…/` folder, so that their versions
  match. The runtime is also on npm:
  `https://cdn.jsdelivr.net/npm/mathterpiece@VERSION/dist/mathterpiece.js`, with the version of the
  `mtp` that compiled the figure.
- A browser loads a `.mtpc` only from a web server. For a page that opens as a file, put the text of
  the `.mtpc` in the page, with each `</` in it written `<\/`:
  `<mtp-model id="wave" src="#wave-data"></mtp-model>` and
  `<script type="application/json" id="wave-data">…</script>`.
- Place a control only where the text needs it, and place as many copies as you like: they all
  change the same figure.
- A component that you do not place does not appear. Place every control that the reader needs.
- An element with a wrong `name` contains an error message in place of the component.

## A text for readers who do not see the figure

A label on a control is read by a screen reader. A canvas has no name of its own: `doc@'…'` in the
source is a note, which appears on the page of `mtp build` and nowhere else. So do both:

1. Write a `doc@'…'` on each canvas: what it contains, and what the reader can change.
2. Copy that text to the page, as `role="img"` and `aria-label="…"` on the `<mtp-canvas>`, as above,
   or as a sentence beside the figure. With an `on-live` in the canvas, use `role="group"` in place
   of `role="img"`, because the canvas then has a button in it.

Put a value that matters in a `readout`: with `role="img"`, a screen reader reads no text inside the
canvas.

## Colors, fonts and width

- The page is dark for the figure when its CSS `color-scheme` is dark. With
  `:root { color-scheme: light dark }` it follows the reader's setting.
- A control has CSS custom properties such as `--mtp-control-rest`, its color.
- A font declared `(font title …)` in the source has `--mtp-title-family`, `--mtp-title-style` and
  `--mtp-title-weight`.
- A canvas is as wide as its element, and as high as its `width` and `height` in the source require.

## Look at the figure with a headless browser

Open `build_wave/index.html` in the headless browser that you have. Wait until `<mtp-model>` has the
attribute `data-mtp-ready`, and take a picture at a width of 390 pixels. This page may be wider than
the window, and it is always light: the example below has the CSS that corrects both. To try a control,
press the part of it with the right `data-mtp-input`:

| Element | Its parts |
|---|---|
| `mtp-button` | `button` |
| `mtp-play` | `button`, `bar-1`, `bar-2` and so on |
| `mtp-toggle` | `box` |
| `mtp-stepper` | `back`, `next`, `dot-1`, `dot-2` and so on |
| `mtp-slider` | `track`, `thumb` |
| `mtp-select` | `option-1`, `option-2` and so on |

With Playwright, for example:

```js
await page.waitForSelector("mtp-model[data-mtp-ready]", { state: "attached" });
await page.click('mtp-stepper [data-mtp-input="next"]');
await page.addStyleTag({ content: ".mtp-inv, .mtp-inv-entry { grid-template-columns: minmax(0, 1fr) }" });
await page.screenshot({ path: "light.png", fullPage: true });
await page.addStyleTag({ content: ":root { color-scheme: dark }" });
await page.screenshot({ path: "dark.png", fullPage: true });

// drag the shape at [1 0] to [2 1], in a canvas with (x -4) (y -3) (width 8) (height 6)
const canvas = page.locator('mtp-canvas[name="v"]');
await canvas.scrollIntoViewIfNeeded();
const box = await canvas.boundingBox();
const at = (x, y) => [box.x + ((x + 4) / 8) * box.width, box.y + (1 - (y + 3) / 6) * box.height];
await page.mouse.move(...at(1, 0));
await page.mouse.down();
await page.mouse.move(...at(2, 1), { steps: 8 });
await page.mouse.up();
```

A click on a bar of a play needs `{ force: true }`, because the row of bars lies over each bar. A
drag does nothing when the canvas is below the window, or when the press is not exactly on the shape:
only a finger may miss it, by up to 22 pixels.

If you have no browser, tell the author that you compiled the figure and did not see it.
