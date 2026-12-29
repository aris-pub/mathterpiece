// Conformance tests of the rule foreach-bounded-length (docs/spec/core.md): a variable of copy k of a
// foreach is none while k is not below the length, and comes back as it was.
import { runtimeOf } from "../../../src/elements.ts";
import { FileRuntime } from "../../file-runtime.ts";
import { describe, expect, it } from "vitest";
import { Runtime } from "../../../src/runtime.ts";
import { compile } from "../compile.ts";
import { input, key, page as pageOf, valueOf } from "../controls/shared.ts";

const N = "(int n 3 (>= 0) (<= 5)) ";

function page(source: string) {
  const rt = new FileRuntime(compile(N + source));
  const v = (name: string) => rt.value(rt.id(name), null);
  const write = (name: string, value: unknown) => rt.write(rt.id(name), null, value);
  return { v, write };
}

describe("rule foreach-bounded-length", () => {
  it.each(["k", "const@k", "(+ k (* 0 n))"])("a variable %s of a copy is none while the copy is none", (value) => {
    const p = page(`(foreach k (max n 1) (real @'v-{k}' ${value})) (real|none w v-4) (real u (or? v-4 9))`);
    expect([p.v("w"), p.v("u")]).toEqual([null, 9]);
    p.write("n", 5);
    expect(p.v("w")).toBeCloseTo(4);
    expect(p.v("u")).toBeCloseTo(4);
    p.write("n", 4);
    expect([p.v("w"), p.v("u")]).toEqual([null, 9]);
  });

  it("a copy that comes back holds the value that it had", () => {
    const p = page("(foreach k n (real @'v-{k}' 0)) (real|none w v-2)");
    p.write("v-2", 7);
    expect(p.v("w")).toBe(7);
    p.write("n", 1);
    expect(p.v("w")).toBe(null);
    p.write("n", 3);
    expect(p.v("w")).toBe(7);
  });

  it("a copy of a foreach in a foreach is none while either copy is none", () => {
    const p = page("(int m 1 (>= 0) (<= 2)) (foreach i n (foreach j m (real @'v-{i}-{j}' (+ i j)))) (real|none w v-2-1)");
    expect(p.v("w")).toBe(null);
    p.write("m", 2);
    expect(p.v("w")).toBe(3);
    p.write("n", 2);
    expect(p.v("w")).toBe(null);
  });
});

describe("rule foreach-bounded-length: options and guards of a copy", () => {
  const N2 = "(int n 2 (>= 0) (<= 4)) ";

  it("shows an option of a copy only while the copy exists", () => {
    const source = `${N2}(int m 0) (select pick m (kind 'buttons') (foreach i n (opt i)))`;
    const model = pageOf(`<mtp-select model="m" name="pick"></mtp-select>`, compile(source));
    const shown = () => [1, 2, 3, 4].map((i) => !input("mtp-select", `option-${i}`).hidden);
    expect(shown()).toEqual([true, true, false, false]);
    runtimeOf(model)!.write(runtimeOf(model)!.id("n"), null, 4);
    expect(shown()).toEqual([true, true, true, true]);
    input("mtp-select", "option-4").click();
    expect(valueOf(model, "m")).toBe(3);
    runtimeOf(model)!.write(runtimeOf(model)!.id("n"), null, 2);
    expect(shown()).toEqual([true, true, false, false]);
    expect(input("mtp-select", "option-4").getAttribute("aria-checked")).toBe("false");
  });

  it("limits a write only by the guards of the copies that exist", () => {
    const source = `${N2}(real m 0.5) (slider f m (from 0) (to 1) (foreach i n (>= m (* i 1/4))))`;
    const model = pageOf(`<mtp-slider model="m" name="f"></mtp-slider>`, compile(source));
    key(input("mtp-slider", "thumb"), "Home");
    expect(valueOf(model, "m")).toBe(0.25);
    runtimeOf(model)!.write(runtimeOf(model)!.id("n"), null, 4);
    key(input("mtp-slider", "thumb"), "Home");
    expect(valueOf(model, "m")).toBe(0.75);
  });
});
