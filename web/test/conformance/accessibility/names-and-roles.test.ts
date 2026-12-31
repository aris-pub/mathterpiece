// Conformance tests of the rules control-names, jumper-roles, mover-roles, view-reading and
// refused-commit-message (docs/spec/accessibility.md).
import { describe, expect, it } from "vitest";
import { all, el, hidden, input, inputs, key, nameOf, open, pass, role, typeInto } from "./shared.ts";

const attr = (e: Element, name: string) => e.getAttribute(`aria-${name}`);
const OPTIONS = "(label 'P') (opt 'x' 'ex') (opt 'y')";
const STEPS = "(in-order (move a (to 1) (duration 1)) (move a (to 2) (duration 1)))";

describe("rule control-names", () => {
  it("the label of a control is its name, read as the text of its string", () => {
    const { write } = open("(real k 0) (string s 'first') (button b (jump k 1) (label s))", "mtp-button b");
    expect(nameOf(input("mtp-button", "button"))).toBe("first");
    write("s", "\\frac{a+b}{2}");
    expect(nameOf(input("mtp-button", "button"))).toBe("\\frac{a+b}{2}");
  });

  it("an option is read by its label, or by its value when it has none", () => {
    open("(int v 2) (select s v (kind 'radio') (label 'P') (opt 1 'one') (opt 2))", "mtp-select s");
    expect([...inputs("mtp-select").values()].map(nameOf)).toEqual(["one", "2"]);
  });
});

describe("rule jumper-roles", () => {
  it("a toggle", () => {
    const { write } = open("(bool on true) (toggle t on (label 'T'))", "mtp-toggle t");
    const box = input("mtp-toggle", "box") as HTMLInputElement;
    expect([role(box), nameOf(box), box.checked]).toEqual(["checkbox", "T", true]);
    write("on", false);
    expect(box.checked).toBe(false);
  });

  it("a slider, whose value is on its thumb", () => {
    const { write } = open("(real a 2.5 (>= 0) (<= 10)) (slider s a (from 10) (to 0) (ticks 5) (label 'A'))", "mtp-slider s");
    const thumb = input("mtp-slider", "thumb");
    expect([role(thumb), nameOf(thumb)]).toEqual(["slider", "A"]);
    expect(["valuenow", "valuemin", "valuemax", "valuetext"].map((k) => attr(thumb, k))).toEqual(["2.5", "0", "10", "2.5"]);
    write("a", 7);
    expect([attr(thumb, "valuenow"), attr(thumb, "valuetext")]).toEqual(["7", "7.0"]);
    expect(role(input("mtp-slider", "track"))).toBeNull();
    const ticks = all("mtp-slider [data-value]");
    expect(ticks.length).toBe(3);
    expect(ticks.every(hidden)).toBe(true);
  });

  it("the two thumbs of a range slider", () => {
    open("(real lo 1) (real hi 3) (range-slider r lo hi (from 0) (to 9) (label 'R'))", "mtp-range-slider r");
    const [low, high] = ["low", "high"].map((n) => input("mtp-range-slider", n));
    expect([low, high].map((e) => [role(e!), nameOf(e!), attr(e!, "valuenow")])).toEqual([
      ["slider", "R, low", "1"],
      ["slider", "R, high", "3"],
    ]);
  });

  it("a dial, whose ends are those of its modular type and whose middle is hidden", () => {
    open("(angle w 30) (dial d w (label 'W') (ticks 90))", "mtp-dial d");
    const thumb = input("mtp-dial", "thumb");
    expect([role(thumb), nameOf(thumb)]).toEqual(["slider", "W"]);
    expect(["valuenow", "valuemin", "valuemax"].map((k) => attr(thumb, k))).toEqual(["30", "0", "360"]);
    expect(role(input("mtp-dial", "ring"))).toBeNull();
    const values = all("mtp-dial *").filter((e) => e.children.length === 0 && e.textContent!.includes("30"));
    expect(values.length).toBeGreaterThan(0);
    expect(values.every(hidden)).toBe(true);
  });

  it("a number field", () => {
    open("(int n 3) (number-field f n (label 'N'))", "mtp-number-field f");
    const box = input("mtp-number-field", "box");
    expect([role(box), nameOf(box), attr(box, "valuenow"), attr(box, "valuetext")]).toEqual(["spinbutton", "N", "3", "3"]);
    expect(["minus", "plus"].map((n) => [role(input("mtp-number-field", n)), nameOf(input("mtp-number-field", n))])).toEqual([
      ["button", "decrease"],
      ["button", "increase"],
    ]);
  });

  it("a text field", () => {
    open("(string t 'hi') (text-field f t (label 'X'))", "mtp-text-field f");
    const box = input("mtp-text-field", "box");
    expect([role(box), nameOf(box)]).toEqual(["textbox", "X"]);
  });

  it.each(["select", "multi-select"])("the menu of a %s", (kind) => {
    const target = kind === "select" ? "(string p 'x')" : "(list[string] p {'x'})";
    open(`${target} (${kind} s p ${OPTIONS})`, `mtp-${kind} s`);
    const menu = input(`mtp-${kind}`, "menu");
    expect([role(menu), nameOf(menu), attr(menu, "haspopup")]).toEqual(["button", "P ex", "listbox"]);
    const list = document.getElementById(attr(menu, "controls")!)!;
    expect([role(list), nameOf(list)]).toEqual(["listbox", "P"]);
    expect([...list.children].map((o) => [role(o), nameOf(o), attr(o, "selected")])).toEqual([
      ["option", "ex", "true"],
      ["option", "y", "false"],
    ]);
  });

  it.each([
    ["select", "buttons", "radio", "radiogroup"],
    ["select", "radio", "radio", "radiogroup"],
    ["multi-select", "buttons", "button", "group"],
    ["multi-select", "checkbox", "checkbox", "group"],
  ])("the options of a %s of kind %s", (kind, shown, each, around) => {
    const target = kind === "select" ? "(string p 'x')" : "(list[string] p {'x'})";
    const { write } = open(`${target} (${kind} s p (kind '${shown}') ${OPTIONS})`, `mtp-${kind} s`);
    const options = [...inputs(`mtp-${kind}`).values()];
    const chosen = () => options.map((o) => attr(o, "checked") === "true" || attr(o, "pressed") === "true" || (o as HTMLInputElement).checked === true);
    expect(options.map((o) => [role(o), nameOf(o)])).toEqual([
      [each, "ex"],
      [each, "y"],
    ]);
    const group = options[0]!.closest(`[role=${around}]`)!;
    expect(nameOf(group)).toBe("P");
    expect(chosen()).toEqual([true, false]);
    write("p", kind === "select" ? "y" : ["y"]);
    expect(chosen()).toEqual([false, true]);
  });

  it("a thumb, a number field and a box show no value when their targets differ", () => {
    open(
      "(scene s (group g (circle_ (r 1)) (circle_ (r 2)))) (slider s1 g.r (from 0) (to 9) (label 'A')) (number-field f g.r (label 'N'))",
      "mtp-slider s1",
      "mtp-number-field f",
    );
    for (const e of [input("mtp-slider", "thumb"), input("mtp-number-field", "box")]) {
      expect([attr(e, "valuenow"), attr(e, "valuetext")]).toEqual([null, null]);
    }
  });
});

describe("rule mover-roles", () => {
  it("the button of a button", () => {
    open("(real k 0) (button b (jump k 1) (label 'B'))", "mtp-button b");
    const b = input("mtp-button", "button");
    expect([role(b), nameOf(b)]).toEqual(["button", "B"]);
  });

  it("a play: its button, and the row of its bars", () => {
    open(`(real a 2) (play p ${STEPS} (label 'L') (labels 'one' 'two'))`, "mtp-play p");
    const button = input("mtp-play", "button");
    const row = el("mtp-play [role=slider]");
    const read = () => ["valuenow", "valuemin", "valuemax", "valuetext"].map((k) => attr(row, k));
    expect([role(button), nameOf(button), nameOf(row)]).toEqual(["button", "L", "L"]);
    expect(read()).toEqual(["2", "0", "2", "2 / 2 · two"]);
    button.click();
    pass(0.3);
    expect(nameOf(button)).toBe("pause");
    pass(3);
    expect(nameOf(button)).toBe("L");
  });

  it("a stepper: its buttons, its dots and their group", () => {
    open(`(real a 2) (stepper s ${STEPS} (label 'S'))`, "mtp-stepper s");
    expect(["back", "next", "dot-1", "dot-2"].map((n) => [role(input("mtp-stepper", n)), nameOf(input("mtp-stepper", n))])).toEqual([
      ["button", "previous step"],
      ["button", "next step"],
      ["button", "step 1"],
      ["button", "step 2"],
    ]);
    const group = input("mtp-stepper", "dot-1").closest("[role=group]")!;
    const current = () => ["dot-1", "dot-2"].filter((n) => attr(input("mtp-stepper", n), "current") === "step");
    expect([nameOf(group), current()]).toEqual(["S: step 2 of 2", ["dot-2"]]);
    input("mtp-stepper", "dot-1").click();
    pass(1.5);
    expect([nameOf(group), current()]).toEqual(["S: step 1 of 2", ["dot-1"]]);
  });

  // The label is the name of the button and of the bars, or of the group of the dots, so the text on the page
  // would be read a second time.
  it("the label on the page is hidden, since each input already has it in its name", () => {
    open(`(real a 0) (stepper s ${STEPS} (label 'S')) (play p ${STEPS} (label 'L'))`, "mtp-stepper s", "mtp-play p");
    expect([el("mtp-play .mtp-label"), el("mtp-stepper .mtp-label")].map((e) => [e.textContent, hidden(e)])).toEqual([["L", true], ["S", true]]);
    expect([nameOf(input("mtp-play", "button")), nameOf(el("mtp-play [role=slider]")), nameOf(el("mtp-stepper [role=group]"))]).toEqual(["L", "L", "S: 2 steps"]);
  });

  it("in explore mode, the count of the steps", () => {
    const { write } = open(`(real a 0) (stepper s ${STEPS} (label 'S')) (play p ${STEPS} (label 'L')) (slider sl a (from 0) (to 9))`, "mtp-stepper s", "mtp-play p");
    write("a", 7);
    expect(nameOf(el("mtp-stepper [role=group]"))).toBe("S: 2 steps");
    expect(attr(el("mtp-play [role=slider]"), "valuetext")).toBe("2 steps");
    const words = all("mtp-play *, mtp-stepper *").filter((e) => e.children.length === 0 && /Exploring/.test(e.textContent!));
    expect(words.length).toBeGreaterThan(0);
    expect(words.every(hidden)).toBe(true);
  });
});

describe("rule view-reading", () => {
  it("a readout is text of the page", () => {
    open("(real a 2) (readout r f'a is {a:.1f}')", "mtp-readout r");
    expect(el("mtp-readout").textContent).toBe("a is 2.0");
    expect(all("mtp-readout [role], mtp-readout [aria-hidden]")).toEqual([]);
  });

  it("a canvas has no role, no name and no description", () => {
    open("(scene s (doc 'a disk') (circle c (doc 'the disk'))) (canvas v (doc 'a view') s)", "mtp-canvas v");
    for (const e of [el("mtp-canvas"), el("mtp-canvas svg")]) {
      expect(["role", "aria-label", "aria-labelledby", "aria-describedby", "title"].map((a) => e.getAttribute(a))).toEqual([null, null, null, null, null]);
    }
    expect(all("mtp-canvas svg title, mtp-canvas svg desc")).toEqual([]);
  });

  it("the formula of a display is an image with no name", () => {
    open("(formula f $'x^2') (display d f)", "mtp-display d");
    const image = el("mtp-display [role=img]");
    expect(["aria-label", "aria-labelledby", "title"].map((a) => image.getAttribute(a))).toEqual([null, null, null]);
  });

  it("the switch of a view says what a press on it does", () => {
    open("(real k 0) (scene s (circle c)) (canvas v s (on-live (jump k 1)))", "mtp-canvas v");
    const s = input("mtp-canvas", "switch");
    expect([role(s), nameOf(s)]).toEqual(["button", "Interactive figure: open it"]);
    s.click();
    expect(nameOf(input("mtp-canvas", "switch"))).toBe("Back to the plain figure");
  });
});

describe("rule refused-commit-message", () => {
  const live = (control: string) => el(`${control} [aria-live]`).textContent;

  it("of a number field, with the value that it shows", () => {
    open("(int n 3 (>= 0) (<= 9)) (number-field f n (label 'N'))", "mtp-number-field f");
    const box = input("mtp-number-field", "box") as HTMLInputElement;
    expect(live("mtp-number-field")).toBe("");
    typeInto(box, "abc");
    key(box, "Enter");
    expect(live("mtp-number-field")).toBe("abc is not allowed. The value is 3.");
  });

  it("of a text field", () => {
    open("(string t 'ab' (length 2)) (text-field f t (label 'T'))", "mtp-text-field f");
    const box = input("mtp-text-field", "box") as HTMLInputElement;
    typeInto(box, "abc");
    key(box, "Enter");
    expect(live("mtp-text-field")).toBe("“abc” is not allowed.");
  });
});
