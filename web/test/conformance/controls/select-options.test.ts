// Conformance tests of the rule select-options (docs/spec/controls.md).
import { describe, expect, it } from "vitest";
import type { Attribute, Type } from "../../../src/doc.ts";
import { compile } from "../compile.ts";
import { control, free, input, mtpc, page, str, valueOf, variable } from "./shared.ts";

type Option = { value: Attribute; label?: Attribute; "label-tex"?: true };

function select(type: Type, value: unknown, options: Option[], as = "buttons") {
  const obj = control("select", "pick", { target: [0, null], as, options, attrs: { label: str("mean") } });
  return page(`<mtp-select model="m" name="pick"></mtp-select>`, mtpc(variable("mean", type, value), obj));
}

const MEANS: Option[] = [
  { value: str("arithmetic"), label: str("\\frac{a+b}{2}"), "label-tex": true },
  { value: str("geometric"), label: str("the geometric mean") },
  { value: str("harmonic") },
];

const option = (i: number) => input("mtp-select", `option-${i}`);
const checked = () => [1, 2, 3].map((i) => option(i).getAttribute("aria-checked") === "true");

describe("rule select-options: a select's options, each a value with an optional label", () => {
  it("shows each option's label, or its value when it has none", () => {
    select("string", "arithmetic", MEANS);
    expect(option(1).querySelector('[role="img"]')!.getAttribute("aria-label")).toBe("\\frac{a+b}{2}");
    expect(option(2).textContent).toBe("the geometric mean");
    expect(option(3).textContent).toBe("harmonic");
  });

  it("writes the chosen option to the target at once", () => {
    const model = select("string", "arithmetic", MEANS);
    expect(checked()).toEqual([true, false, false]);
    option(3).click();
    expect(valueOf(model, "mean")).toBe("harmonic");
    expect(checked()).toEqual([false, false, true]);
    expect(model.scheduler!.busy()).toBe(false);
  });

  it("shows no option chosen when the target holds no option's value", () => {
    const model = select("string", "median", MEANS);
    expect(checked()).toEqual([false, false, false]);
    expect(document.querySelector("mtp-select .mtp-error")).toBe(null);
    model.runtime!.write(0, null, "geometric");
    expect(checked()).toEqual([false, true, false]);
  });

  it("takes options of any type, and shows a number's value", () => {
    const model = select("int", 3, [{ value: free("int", 3) }, { value: free("int", 4) }, { value: free("int", 6) }]);
    expect([1, 2, 3].map((i) => option(i).textContent)).toEqual(["3", "4", "6"]);
    option(3).click();
    expect(valueOf(model, "mean")).toBe(6);
  });
});

describe("rule select-options: a source that the compiler compiles", () => {
  const compiled = (source: string) => page(`<mtp-select model="m" name="pick"></mtp-select>`, compile(source));

  it("shows each option's label or value, and writes the chosen value", () => {
    const model = compiled(`(string m 'x') (select pick m (kind 'buttons') (opt 'x' $'\\frac{a}{b}') (opt 'y' 'why') (opt 'z'))`);
    expect(option(1).querySelector('[role="img"]')!.getAttribute("aria-label")).toBe("\\frac{a}{b}");
    expect([option(2).textContent, option(3).textContent]).toEqual(["why", "z"]);
    expect(checked()).toEqual([true, false, false]);
    option(3).click();
    expect(valueOf(model, "m")).toBe("z");
    expect(checked()).toEqual([false, false, true]);
  });

  it("is a menu with no kind", () => {
    const model = compiled(`(string m 'x') (select pick m (opt 'x') (opt 'y'))`);
    input("mtp-select", "menu").click();
    option(2).click();
    expect(valueOf(model, "m")).toBe("y");
  });

  it("writes an int and a ratio to a real as a real", () => {
    const model = compiled("(real m 1) (select pick m (kind 'buttons') (opt 1) (opt 1/2) (opt 2.5))");
    expect([1, 2, 3].map((i) => option(i).textContent)).toEqual(["1", "1/2", "2.5"]);
    option(2).click();
    expect(valueOf(model, "m")).toBe(0.5);
    expect(checked()).toEqual([false, true, false]);
  });

  it("writes none, and a value that reads a variable", () => {
    const model = compiled("(string q 'y') (string|none m 'x') (select pick m (kind 'radio') (opt none 'no') (opt (concat q '!')))");
    option(1).click();
    expect(valueOf(model, "m")).toBe(null);
    model.runtime!.write(model.runtime!.id("q"), null, "z");
    option(2).click();
    expect(valueOf(model, "m")).toBe("z!");
  });

  it("has the options of a foreach", () => {
    const model = compiled("(int m 0) (select pick m (kind 'buttons') (foreach i 3 (opt (* 2 i) f'no. {i}')))");
    expect([1, 2, 3].map((i) => option(i).textContent)).toEqual(["no. 0", "no. 1", "no. 2"]);
    option(3).click();
    expect(valueOf(model, "m")).toBe(4);
  });

  it.each([
    ["bool", "(bool m true)", "(opt true) (opt false)", ["true", "false"]],
    ["point", "(point m [0 0])", "(opt [1 2]) (opt [0.5 0])", ["[1.0 2.0]", "[0.5 0.0]"]],
    ["list of strings", "(list[string] m {})", "(opt {'a' 'b'}) (opt {})", ["{a b}", "{}"]],
    ["list of ints", "(list[int] m {})", "(opt {1 2}) (opt {3})", ["{1 2}", "{3}"]],
    ["complex", "(complex m 0)", "(opt 1+2i) (opt 0-1i)", ["1.0+2.0i", "0.0-1.0i"]],
  ])("shows a value of type %s as fmt writes it, when the option has no label", (_type, variable_, options, texts) => {
    compiled(`${variable_} (select pick m (kind 'buttons') ${options})`);
    expect([1, 2].map((i) => option(i).textContent)).toEqual(texts);
  });
});
