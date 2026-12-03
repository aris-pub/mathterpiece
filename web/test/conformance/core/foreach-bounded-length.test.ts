// Conformance tests of the rule foreach-bounded-length (docs/spec/core.md): a variable of copy k of a
// foreach is none while k is not below the length, and comes back as it was.
import { describe, expect, it } from "vitest";
import { Runtime } from "../../../src/runtime.ts";
import { compile } from "../compile.ts";

const N = "(int n 3 (>= 0) (<= 5)) ";

function page(source: string) {
  const rt = new Runtime(compile(N + source));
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
