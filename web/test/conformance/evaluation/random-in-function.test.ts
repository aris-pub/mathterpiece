// Conformance tests of the rules random-in-function and random-argument-numbers
// (docs/spec/evaluation.md).
import { describe, expect, it } from "vitest";
import { live } from "../compile.ts";
import { hash, u } from "./shared.ts";

/** The numbers of a real: its kind, and the two halves of its bits. */
function numbers(x: number): number[] {
  const bits = new DataView(new ArrayBuffer(8));
  bits.setFloat64(0, x);
  return [2, bits.getUint32(0), bits.getUint32(4)];
}

describe("rule random-in-function: a random call in the body of a function", () => {
  it("has a value of its own for each argument, and draws all of them again for a new seed", () => {
    const [rt, v] = live(`(import rand rand) (rand-seed s 7) (int n 5 (>= 0) (<= 200))
(list[real] tosses (map (range 0 n) (fn k (rand))))`);
    const expected = (seed: number, n: number) => Array.from({ length: n }, (_, k) => u(seed, hash(0, ...numbers(k)), 0));
    expect(v("tosses")).toEqual(expected(7, 5));
    rt.write(rt.id("n"), null, 200);
    expect(v("tosses")).toEqual(expected(7, 200));
    rt.write(rt.id("s"), null, 8);
    expect(v("tosses")).toEqual(expected(8, 200));
  });
});

describe("rule random-argument-numbers: the numbers of an argument", () => {
  it("are the same for 0 and -0, which a writer may write", () => {
    const [rt, v] = live(`(import rand rand) (rand-seed s 7) (real k 0) (func f ((real a)) (rand)) (real a (f k))`);
    const at0 = v("a");
    expect(at0).toBe(u(7, hash(0, 2, 0, 0), 0));
    rt.write(rt.id("k"), null, -0);
    expect(v("a")).toBe(at0);
  });
});
