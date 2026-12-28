// The functions on reals of the runtime give the binary64 number nearest to the exact value, for the
// cases that scripts/correct_cases.py works out (docs/spec/evaluation.md, rule
// correctly-rounded-reals).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import * as correct from "../src/correct.ts";

const FILE = process.env.CORRECT_CASES ?? resolve(import.meta.dirname, "../../tests/shared/correct.json");
const CASES = JSON.parse(readFileSync(FILE, "utf8")) as Record<string, [number[], number | number[] | null][]>;

const FUNCTIONS: Record<string, (...xs: number[]) => unknown> = {
  ...(correct as unknown as Record<string, (...xs: number[]) => unknown>),
  "to-degrees": correct.toDegrees,
  "to-radians": correct.toRadians,
  "log-base": correct.log,
  "complex-power": (a, b, c, d) => correct.complexPower([a!, b!], [c!, d!]),
};

describe("each function on reals is correctly rounded", () => {
  it.each(Object.keys(CASES))("%s", (name) => {
    const wrong = CASES[name]!.filter(([args, value]) => JSON.stringify(FUNCTIONS[name]!(...args)) !== JSON.stringify(value));
    expect(wrong).toEqual([]);
  });
});
