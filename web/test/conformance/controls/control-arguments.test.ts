// Conformance tests of the rule control-arguments (docs/spec/controls.md).
import { describe, expect, it } from "vitest";
import {
  ANGLE,
  REAL_0_1,
  bool,
  canvas,
  control,
  guard,
  input,
  mtpc,
  none,
  num,
  onView,
  page,
  place,
  press,
  scene,
  str,
  typeInto,
  valueOf,
  variable,
} from "./shared.ts";
import type { Entry } from "../../build.ts";
import { el, open } from "../accessibility/shared.ts";

// The variables that the controls below write, at these positions.
const VARS = [
  variable("k", REAL_0_1, 0.5),
  variable("theta", ANGLE, 0),
  variable("word", "string", "a"),
  variable("curves", { list: "string" }, []),
  variable("b", "bool", false),
  variable("hi", REAL_0_1, 0.8),
];
const [K, THETA, WORD, CURVES, B, HI] = [0, 1, 2, 3, 4, 5];

// Each new kind of control, with the given label and further keys, and the input that the reader
// uses first.
const KINDS: [string, (label: string, more?: object) => Entry, string][] = [
  [
    "slider",
    (label, more = {}) =>
      control("slider", "c", { target: [K, null], attrs: { label: str(label), from: num(0), to: num(1), step: none(), ticks: none() }, ...more }),
    "thumb",
  ],
  [
    "range-slider",
    (label, more = {}) =>
      control("range-slider", "c", {
        low: [K, null],
        high: [HI, null],
        attrs: { label: str(label), from: num(0), to: num(1), step: none(), ticks: none() },
        ...more,
      }),
    "low",
  ],
  ["dial", (label, more = {}) => control("dial", "c", { target: [THETA, null], attrs: { label: str(label), step: none(), ticks: none() }, ...more }), "thumb"],
  [
    "number-field",
    (label, more = {}) =>
      control("number-field", "c", { target: [K, null], attrs: { label: str(label), step: num(0.1), buttons: bool(true), typing: bool(true) }, ...more }),
    "box",
  ],
  ["text-field", (label, more = {}) => control("text-field", "c", { target: [WORD, null], attrs: { label: str(label) }, ...more }), "box"],
  [
    "toggle",
    (label, more = {}) =>
      control("toggle", "c", {
        target: [B, null],
        attrs: { label: str(label) },
        ...more,
      }),
    "box",
  ],
  [
    "select",
    (label, more = {}) =>
      control("select", "c", { target: [WORD, null], options: [{ value: str("a") }, { value: str("b") }], attrs: { label: str(label), kind: str("menu") }, ...more }),
    "menu",
  ],
  [
    "multi-select",
    (label, more = {}) =>
      control("multi-select", "c", { target: [CURVES, null], options: [{ value: str("a") }], attrs: { label: str(label), kind: str("menu") }, ...more }),
    "menu",
  ],
];

const disabled = (el: HTMLElement) => (el as HTMLInputElement).disabled === true || el.getAttribute("aria-disabled") === "true";

describe("rule control-arguments: every control takes a label, active, in, priority, doc and conditions", () => {
  for (const [kind, make, first] of KINDS) {
    const tag = `mtp-${kind}`;

    it(`a ${kind} shows its label`, () => {
      page(`<${tag} model="m" name="c"></${tag}>`, mtpc(...VARS, make("the label")));
      expect(document.querySelector(tag)!.textContent).toContain("the label");
      expect(document.querySelector(`${tag} .mtp-error`)).toBe(null);
    });

    it(`a ${kind} whose active is false takes no input`, () => {
      page(`<${tag} model="m" name="c"></${tag}>`, mtpc(...VARS, make("l", { active: bool(false) })));
      expect(document.querySelector(tag)!.hasAttribute("data-mtp-inactive")).toBe(true);
      expect(disabled(input(tag, first))).toBe(true);
    });

    it(`a ${kind} that belongs only to a quiet view is folded away`, () => {
      const view = VARS.length + 2;
      const doc = mtpc(...VARS, make("l", { views: [view] }), scene("s"), canvas("v", VARS.length + 1), onView("on-live", view));
      page(`<${tag} model="m" name="c"></${tag}>`, doc);
      expect(document.querySelector(tag)!.hasAttribute("data-mtp-folded")).toBe(true);
    });
  }

  describe("a play and a stepper show their label as a slider does", () => {
    const STEPS = "(in-order (move a (to 1) (duration 1)) (move a (to 2) (duration 1)))";
    const MOVERS: [string, string, string][] = [
      ["a play", "mtp-play", `play c ${STEPS}`],
      ["a play with buttons and labels", "mtp-play", `play c ${STEPS} (buttons true) (labels 'Grow' 'Shrink')`],
      ["a stepper", "mtp-stepper", `stepper c ${STEPS}`],
    ];
    const shown = (tag: string) => {
      const label = el(`${tag} .mtp-label`);
      return label.hidden ? null : label.textContent;
    };

    for (const [name, tag, form] of MOVERS) {
      it(`${name}: in the same element, before the rest of the control`, () => {
        open(`(real a 0) (${form} (label 'the label')) (slider s a (from 0) (to 2) (label 'the label'))`, `${tag} c`, "mtp-slider s");
        expect(shown(tag)).toBe("the label");
        const [mine, slider] = [el(`${tag} .mtp-label`), el("mtp-slider .mtp-label")];
        expect([mine.tagName, mine.className]).toEqual([slider.tagName, slider.className]);
        expect(el(tag).firstElementChild).toBe(mine);
        expect(document.querySelectorAll(`${tag} .mtp-label`).length).toBe(1);
      });

      it(`${name}: none without a label`, () => {
        open(`(real a 0) (${form})`, `${tag} c`);
        expect(shown(tag)).toBe(null);
        open(`(real a 0) (${form} (label ''))`, `${tag} c`);
        expect(shown(tag)).toBe(null);
      });

      it(`${name}: a label that changes with a variable, and one in TeX as the text of its string`, () => {
        const { write } = open(`(real a 0) (string word 'one') (${form} (label word))`, `${tag} c`);
        expect(shown(tag)).toBe("one");
        write("word", "");
        expect(shown(tag)).toBe(null);
        write("word", "\\frac{a}{2}");
        expect(shown(tag)).toBe("\\frac{a}{2}");
      });
    }

    it("the count of a play with buttons and labels stays as it is", () => {
      const { write } = open(`(real a 0) (play c ${STEPS} (label 'the label') (buttons true) (labels 'Grow' 'Shrink'))`, "mtp-play c");
      write("a", 1);
      expect(el("mtp-play .mtp-count").textContent).toBe("1 / 2 · Grow");
    });
  });

  it("a slider's guard clamps what it writes", () => {
    const slider = control("slider", "c", {
      target: [K, null],
      guards: [guard([K, null], "<=", 0.6)],
      attrs: { label: str(""), from: num(0), to: num(1), step: none(), ticks: none() },
    });
    const model = page(`<mtp-slider model="m" name="c"></mtp-slider>`, mtpc(...VARS, slider));
    const track = input("mtp-slider", "track");
    place(track, 0, 0, 116, 24);
    press(track, 98);
    expect(valueOf(model, "k")).toBe(0.6);
  });

  it("a number field's guard clamps a typed value", () => {
    const field = control("number-field", "c", {
      target: [K, null],
      guards: [guard([K, null], ">=", 0.25)],
      attrs: { label: str(""), step: num(0.1), buttons: bool(true), typing: bool(true) },
    });
    const model = page(`<mtp-number-field model="m" name="c"></mtp-number-field>`, mtpc(...VARS, field));
    const box = input("mtp-number-field", "box") as HTMLInputElement;
    typeInto(box, "0.1");
    box.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    expect(valueOf(model, "k")).toBe(0.25);
  });
});
