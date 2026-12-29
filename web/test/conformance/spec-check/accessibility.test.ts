// Rules of docs/spec/accessibility.md, checked from the text of the spec alone.
import { describe, expect, it } from "vitest";
import { el, input, inputs, isOff, key, nameOf, open, pass, press, tabbable, typeInto } from "../accessibility/shared.ts";
import { place } from "../controls/shared.ts";

const attr = (e: Element, ...names: string[]) => names.map((n) => e.getAttribute(n));
const VALUE = ["aria-valuenow", "aria-valuemin", "aria-valuemax", "aria-valuetext"];

describe("Rule control-names and Rule jumper-roles", () => {
  it.each([
    ["(list[int] xs {})", "(opt {1 2})", "{1 2}"],
    ["(list[real] xs {})", "(opt {1 2.5})", "{1.0 2.5}"],
    ["(real xs 0)", "(opt 1)", "1"],
    ["(real xs 0)", "(opt 1.0)", "1.0"],
    ["(real xs 0)", "(opt 1e20)", "1e+20"],
    ["(bool xs true)", "(opt false)", "false"],
    ["(point xs [0 0])", "(opt [1 -2.5])", "[1.0 -2.5]"],
    ["(ratio xs 0)", "(opt (/ 1 3))", "1/3"],
    ["(string xs '')", "(opt $'\\frac{a}{2}')", "\\frac{a}{2}"],
  ])("%s with the option %s and no label", (decl, opt, name) => {
    open(`${decl} (select s xs (kind 'buttons') ${opt})`, "mtp-select s");
    expect(nameOf(input("mtp-select", "option-1"))).toBe(name);
  });

  it("the value text of a thumb is the value as fmt writes it", () => {
    const p = open("(real k 1e-7) (int n 3) (slider s k (from 1) (to -1) (label 'K')) (slider t n (from 0) (to 9)) (number-field f k (label 'K'))", "mtp-slider s", "mtp-slider t", "mtp-number-field f");
    expect(attr(input("[name=s]", "thumb"), ...VALUE)).toEqual(["1e-7", "-1", "1", "1e-07"]);
    expect(attr(input("[name=t]", "thumb"), ...VALUE)).toEqual(["3", "0", "9", "3"]);
    p.write("k", 1e16);
    expect(attr(input("[name=s]", "thumb"), "aria-valuetext")).toEqual(["1e+16"]);
    expect(attr(input("[name=f]", "box"), "aria-valuetext")).toEqual(["1e+16"]);
  });

  it("the name of a menu is the label and the options chosen", () => {
    const p = open("(list[int] xs {2 1}) (multi-select m xs (label 'pick') (opt 1 'one') (opt 2 'two') (opt 3))", "mtp-multi-select m");
    const menu = input("mtp-multi-select", "menu");
    expect(nameOf(menu)).toMatch(/^pick one\W+two$/);
    p.write("xs", []);
    expect(nameOf(menu)).toBe("pick");
    menu.click();
    expect(el("mtp-multi-select [role=listbox]").getAttribute("aria-multiselectable")).toBe("true");
  });
});

describe("Rule mover-roles", () => {
  it("the row of the bars of a play", () => {
    const p = open(
      "(real k 0) (play p (in-order (move k (to 1) (duration 1)) (move k (to 2) (duration 1)) (move k (to 3) (duration 1))) (buttons true) (label 'run') (labels 'Grow' 'Shrink')) (play q (move k (to 3) (duration 1)))",
      "mtp-play p", "mtp-play q",
    );
    const row = (n: string) => el(`[name=${n}] [role=slider]`);
    expect([nameOf(row("p")), ...attr(row("p"), ...VALUE)]).toEqual(["run", "0", "0", "3", "3 steps"]);
    expect(attr(row("q"), ...VALUE)).toEqual(["0", "0", "1", "1 step"]);
    p.write("k", 1);
    expect(attr(row("p"), ...VALUE)).toEqual(["1", "0", "3", "1 / 3 · Grow"]);
    p.write("k", 3);
    expect(attr(row("p"), ...VALUE)).toEqual(["3", "0", "3", "3 / 3"]);
    expect(attr(row("q"), ...VALUE)).toEqual(["1", "0", "1", "1 / 1"]);
  });
});

describe("Rule refused-commit-message", () => {
  it.each([
    ["(real t 1 (<= 5))", "8", "8 is not allowed. The value is 5.0."],
    ["(int t 1)", "x y", "x y is not allowed. The value is 1."],
    ["(int t 1)", "", " is not allowed. The value is 1."],
  ])("%s after the text '%s'", (decl, text, message) => {
    open(`${decl} (number-field f t)`, "mtp-number-field f");
    typeInto(input("mtp-number-field", "box") as HTMLInputElement, text);
    key(input("mtp-number-field", "box"), "Enter");
    expect(el("mtp-number-field [aria-live]").textContent).toBe(message);
  });
});

describe("Rule control-keys", () => {
  it("Alt, Control and Meta keep the arrow keys from a thumb, and not Home and End", () => {
    const p = open("(real k 0.5) (slider s k (from 0) (to 1))", "mtp-slider s");
    key(input("mtp-slider", "thumb"), "ArrowRight", { ctrlKey: true });
    expect(p.value("k")).toBe(0.5);
    key(input("mtp-slider", "thumb"), "End", { ctrlKey: true });
    expect(p.value("k")).toBe(1);
  });

  it("Shift changes nothing on a thumb", () => {
    const p = open("(real k 0.5) (slider s k (from 0) (to 1) (step 0.125))", "mtp-slider s");
    key(input("mtp-slider", "thumb"), "ArrowRight", { shiftKey: true });
    expect(p.value("k")).toBe(0.625);
  });

  it("a menu opens with its first option active when none is chosen", () => {
    const p = open("(int m 2) (select s m (opt 1) (opt 2) (opt 3))", "mtp-select s");
    const list = el("mtp-select [role=listbox]");
    const active = () => document.getElementById(list.getAttribute("aria-activedescendant")!)!.dataset.mtpInput;
    key(input("mtp-select", "menu"), "ArrowUp");
    expect(active()).toBe("option-2");
    key(list, "Escape");
    p.write("m", 9);
    key(input("mtp-select", "menu"), "Enter");
    expect(active()).toBe("option-1");
  });

  const PLAY = "(real k 0) (play p (in-order (move k (to 1) (duration 1)) (move k (to 2) (duration 1)) (move k (to 3) (duration 1))) (buttons true))";
  const step = () => el("mtp-play").getAttribute("data-mtp-step");
  it("the arrows of a play", () => {
    const p = open(PLAY, "mtp-play p");
    const b = input("mtp-play", "button");
    key(b, "ArrowLeft");
    pass(0.1);
    expect([step(), p.value("k")]).toEqual(["0", 0]);
    p.write("k", 2);
    key(b, "ArrowRight");
    pass(0.1);
    expect(step()).toBe("3");
    pass(0.5);
    // Step 3 started more than 300 milliseconds before.
    key(b, "ArrowLeft");
    pass(0.1);
    expect([step(), (p.value("k") as number) < 2.2]).toEqual(["3", true]);
    key(b, "ArrowLeft");
    pass(0.1);
    expect(step()).toBe("2");
    key(b, "ArrowRight", { repeat: true });
    expect(step()).toBe("2");
    pass(3);
    key(b, "ArrowRight");
    pass(0.1);
    expect([step(), p.value("k")]).toEqual(["3", 3]);
  });

  it("the arrows do nothing on a play with one bar, and Space presses its button", () => {
    const p = open("(real k 0) (play p (in-order (move k (to 1) (duration 1)) (move k (to 2) (duration 1))))", "mtp-play p");
    const row = el("mtp-play [role=slider]");
    key(row, "ArrowRight");
    pass(0.5);
    expect(p.value("k")).toBe(0);
    key(row, " ");
    pass(0.5);
    expect(p.value("k")).toBeCloseTo(0.5, 6);
  });
});

describe("Rule page-keys", () => {
  const SRC = "(real k 0) (bool on true) (int m 1) (real j 0) (stepper q (in-order (jump k 1) (jump k 2))) (select s m (kind 'buttons') (opt 1) (opt 2)) (slider z j (from 0) (to 1)) (toggle t on)";
  it("act from the page, and not from another control or another play", () => {
    const p = open(SRC, "mtp-stepper q", "mtp-select s", "mtp-slider z", "mtp-toggle t");
    key(input("mtp-select", "option-1"), "ArrowRight");
    key(input("mtp-slider", "thumb"), "ArrowRight");
    key(input("mtp-toggle", "box"), "ArrowRight");
    expect(p.value("k")).toBe(0);
    (document.activeElement as HTMLElement).blur();
    key(document.body, "ArrowRight");
    pass(0.1);
    expect(p.value("k")).toBe(1);
    key(document.body, "ArrowRight", { altKey: true });
    pass(0.1);
    expect(p.value("k")).toBe(1);
  });
});

describe("Rule inputs-turned-off and Rule focus-order", () => {
  it("each input of a play and a stepper that are not active", () => {
    const p = open("(bool on false) (real k 0) (play p (in-order (jump k 1) (jump k 2)) (buttons true) (active on)) (stepper q (in-order (jump k 1) (jump k 2)) (active on))", "mtp-play p", "mtp-stepper q");
    for (const [name, e] of [...inputs("mtp-play"), ...inputs("mtp-stepper")]) {
      expect(isOff(e) || isOff(e.closest("[role=slider]") ?? e), name).toBe(true);
      expect(tabbable(e), name).toBe(false);
      e.click();
      press(e, 1);
      key(e, " ");
      key(e, "ArrowRight");
    }
    key(document.body, "ArrowRight");
    pass(0.1);
    expect(p.value("k")).toBe(0);
  });

  it("a press on a track or a ring moves the focus to the thumb", () => {
    open("(real a 0.2) (real b 0.8) (angle t 0) (range-slider q a b (from 0) (to 1)) (dial d t) (slider s a (from 0) (to 1))", "mtp-range-slider q", "mtp-dial d", "mtp-slider s");
    for (const [tag, part, x, thumb] of [["mtp-range-slider", "track", 90, "high"], ["mtp-range-slider", "track", 20, "low"], ["mtp-dial", "ring", 90, "thumb"], ["mtp-slider", "track", 40, "thumb"]] as const) {
      place(input(tag, part), 0, 0, 116, 16);
      press(input(tag, part), x);
      expect(document.activeElement).toBe(input(tag, thumb));
    }
  });
});
