// Conformance tests of the rule write-decision (docs/spec/concurrency.md): the runtime accepts a write
// that priority does not reject, brings it into the conditions of the container (rule
// writes-to-conditions), and cancels the old owner, even when the value is not written.
import { describe, expect, it } from "vitest";
import { compile } from "../compile.ts";
import { input, key, page, pass, typeInto, valueOf } from "../controls/shared.ts";

const button = (name: string) => `<mtp-button model="m" name="${name}"></mtp-button>`;
const press = (name: string) => (document.querySelector(`mtp-button[name="${name}"] button`) as HTMLButtonElement).click();

describe("rule write-decision: a number field commits a value that is not written while a movement runs", () => {
  it.each([
    ["(int k 0 (> -1) (< 5))", "7"],
    ["(int k 0 (> -1) (< 5))", "-3"],
    ["(real k 0 (> -1) (< 5))", "7"],
    ["(int k 0 (one-of 0 1 2 3 4))", "7"],
  ])("%s keeps its value at the commit of %s, and the movement stops", (declared, typed) => {
    const source = `${declared} (button go (move k (to 4) (duration 2))) (number-field nf k)`;
    const model = page(button("go") + `<mtp-number-field model="m" name="nf"></mtp-number-field>`, compile(source));
    press("go");
    pass(0.6);
    const at = valueOf(model, "k");
    expect(at).not.toBe(0);
    const box = input("mtp-number-field", "box") as HTMLInputElement;
    typeInto(box, typed);
    key(box, "Enter");
    pass(2);
    expect(valueOf(model, "k")).toBe(at);
  });
});

describe("rule write-decision: a button writes a list that is not written while a movement runs", () => {
  it.each([
    ["(list[real] l {0 0} (length 2))", "{1 2 3}"],
    ["(list[(real (> -1))] l {0 0})", "{-5 0}"],
  ])("%s keeps its value at the write of %s, and the movement stops", (declared, written) => {
    // b writes a free variable, so the compiler does not know the value (rule written-values).
    const source = `${declared} (list[real] w ${written}) (button go (move l (to {4 4}) (duration 2))) (button b (jump l w))`;
    const model = page(button("go") + button("b"), compile(source));
    press("go");
    pass(0.6);
    const at = valueOf(model, "l") as number[];
    expect(at[0]).toBeGreaterThan(0);
    press("b");
    pass(2);
    expect(valueOf(model, "l")).toEqual(at);
  });
});
