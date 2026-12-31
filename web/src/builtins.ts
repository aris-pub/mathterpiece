// The built-in functions (docs/reference.md "Functions" and "Operators"), as the compiler folds
// them (mathterpiece/middle/evaluate.py). A built-in called where it is undefined gives none (null):
// the compiler has already proved where that may happen and typed the result to allow it. Every
// result is clamped to the number limit (Rule number-limit, docs/spec/evaluation.md), so a result
// past the largest binary64 number is not none.
import { colorOf } from "./color-names.ts";
import { colorFrom, lightDark, mix } from "./colors.ts";
import { compare, exactOf, isBig, nearest, toReal, wrap, type Exact } from "./exact.ts";
import * as correct from "./correct.ts";
import { nextSeed } from "./random.ts";

export class Complex {
  constructor(
    readonly re: number,
    readonly im: number,
  ) {}
}

/** A value of a tagged union, with its kind: "string", "color", "point" or "list". The runtime holds
 * a string and a color both as strings, and a point and a list both as arrays, so a value of a union
 * that has both keeps its kind here (docs/spec/compiled-format.md, rule mtpc-values). */
export class Tagged {
  constructor(
    readonly kind: string,
    readonly value: unknown,
  ) {}
}

/** An object given as a value: a shape, a transition, an animation. */
export class Ref {
  constructor(readonly id: number) {}
}

/** The family, the style, the weight and the size of a font, by which two fonts are equal
 * (docs/spec/evaluation.md, rule equality-by-content). */
export class FontParts {
  constructor(readonly parts: unknown[]) {}
}

export type Point = number[];
export type Transform = number[];

/** Raised by a built-in where it is undefined; the caller turns it into none. */
export class Undefined extends Error {}

/** The number limit: a real is clamped to 1e150, the binary64 number nearest to 10^150. */
export const LIMIT = 1e150;

function check(ok: boolean): void {
  if (!ok) throw new Undefined();
}

/** x clamped to the number limit. A NaN has no exact value to clamp, so it is undefined. No number is
 * -0, which 0 + turns into 0. */
export function limit(x: number): number {
  check(!Number.isNaN(x));
  return x > LIMIT ? LIMIT : x < -LIMIT ? -LIMIT : 0 + x;
}

/** Each number of a value clamped: a number, each part of a complex, each number of a list. */
export function clamp(v: unknown): unknown {
  if (typeof v === "number") return limit(v);
  if (v instanceof Complex) return new Complex(limit(v.re), limit(v.im));
  if (Array.isArray(v)) return v.map(clamp);
  return v;
}

function complex(x: unknown): Complex {
  return x instanceof Complex ? x : new Complex(toReal(x) as number, 0);
}

function isComplex(a: unknown, b: unknown): boolean {
  return a instanceof Complex || b instanceof Complex;
}

function defined<T>(v: T | null): T {
  check(v !== null);
  return v!;
}

export function mod(a: number, b: number): number {
  check(b !== 0);
  // % on two numbers is exact, and the sum with b rounds once.
  const m = a % b;
  return m !== 0 && m < 0 !== b < 0 ? m + b : m + 0;
}

function ratio(a: number, b: number): number {
  check(b !== 0);
  return a / b;
}

type Frac = correct.Frac;
const { addFractions: plus, subtractFractions: minus, multiplyFractions: by, frac, once } = correct;

/** The product of the arguments, exact and rounded once, with a number times each item of a point or a
 * list (docs/spec/evaluation.md, rule correctly-rounded-reals). */
function product(xs: number[]): number {
  if (xs.length === 2) return xs[0]! * xs[1]!;
  let m = 1n;
  let e = 0;
  for (const x of xs) {
    const [f, k] = exactOf(x);
    m *= f;
    e += k;
  }
  return nearest(m, e);
}

function sum(xs: number[]): number {
  if (xs.length <= 2) return xs.length === 2 ? xs[0]! + xs[1]! : xs[0]!;
  const parts = xs.map(exactOf);
  const low = Math.min(...parts.map(([, k]) => k));
  let m = 0n;
  for (const [f, k] of parts) m += f << BigInt(k - low);
  return nearest(m, low);
}

/** The sum, the difference or the product of several reals, exact and rounded once. */
export function exactly(name: "+" | "-" | "*", xs: number[]): number {
  if (name === "*") return product(xs);
  return sum(name === "+" ? xs : [xs[0]!, ...xs.slice(1).map((x) => -x)]);
}

function negate(a: unknown): unknown {
  if (Array.isArray(a)) return a.map(negate);
  if (a instanceof Complex) return new Complex(0 - a.re, 0 - a.im);
  return 0 - (a as number);
}

function add(xs: unknown[]): unknown {
  if (Array.isArray(xs[0])) return xs[0].map((_, i) => add(xs.map((x) => (x as unknown[])[i])));
  if (!xs.some((x) => x instanceof Complex)) return limit(sum(xs as number[]));
  const cs = xs.map(complex);
  return clamp(new Complex(sum(cs.map((c) => c.re)), sum(cs.map((c) => c.im))));
}

/** The product of complex numbers, with each part exact and rounded once. */
function complexProduct(xs: Complex[]): Complex {
  let [re, im]: [Frac, Frac] = [
    [1n, 1n],
    [0n, 1n],
  ];
  for (const c of xs) {
    const [x, y] = [frac(c.re), frac(c.im)];
    [re, im] = [minus(by(re, x), by(im, y)), plus(by(re, y), by(im, x))];
  }
  return new Complex(once(re), once(im));
}

export function times(xs: unknown[]): unknown {
  const list = xs.find((x) => Array.isArray(x)) as unknown[] | undefined;
  if (list) return list.map((_, i) => times(xs.map((x) => (Array.isArray(x) ? x[i] : x))));
  return xs.some((x) => x instanceof Complex) ? clamp(complexProduct(xs.map(complex))) : limit(product(xs as number[]));
}

function divide(a: unknown, b: unknown): unknown {
  // A point divided by a number, part by part (docs/spec/builtins.md, rule list-arithmetic).
  if (Array.isArray(a)) return a.map((x) => divide(x, b));
  if (isComplex(a, b)) {
    const x = complex(a);
    const y = complex(b);
    check(y.re !== 0 || y.im !== 0);
    const [p, q, u, v] = [x.re, x.im, y.re, y.im].map(frac) as [Frac, Frac, Frac, Frac];
    const [n, m] = plus(by(u, u), by(v, v));
    const over = (w: Frac): number => once([w[0] * m, w[1] * n]);
    return clamp(new Complex(over(plus(by(p, u), by(q, v))), over(minus(by(q, u), by(p, v)))));
  }
  return limit(ratio(a as number, b as number));
}

function power(a: unknown, b: unknown): unknown {
  if (isComplex(a, b)) {
    const [x, y] = [complex(a), complex(b)];
    const [re, im] = defined(correct.complexPower([x.re, x.im], [y.re, y.im]));
    return clamp(new Complex(re, im));
  }
  return limit(defined(correct.power(a as number, b as number)));
}

// No value is changed once made, so whether two long lists are equal is kept for the two: a
// figure may compare the same lists for each of hundreds of shapes.
const LONG = 16;
const longEqual = new WeakMap<unknown[], WeakMap<unknown[], boolean>>();

function equalLong(a: unknown[], b: unknown[]): boolean {
  let row = longEqual.get(a);
  const known = row?.get(b);
  if (known !== undefined) return known;
  let same = true;
  for (let i = 0; i < a.length && same; i++) {
    const x = a[i];
    const y = b[i];
    same = typeof x === "number" && typeof y === "number" ? x === y : equal(x, y);
  }
  if (!row) longEqual.set(a, (row = new WeakMap()));
  row.set(b, same);
  return same;
}

/** Two values of one type equal: colors as colors, points and lists item by item. */
export function equal(a: unknown, b: unknown): boolean {
  if (a === null || b === null) return a === b;
  if (a instanceof Tagged || b instanceof Tagged) {
    return a instanceof Tagged && b instanceof Tagged && a.kind === b.kind && equal(a.value, b.value);
  }
  if (isBig(a) || isBig(b)) {
    const number = (x: unknown) => typeof x === "number" || isBig(x);
    return number(a) && number(b) && compare(a as Exact, b as Exact) === 0;
  }
  if (Array.isArray(a) && Array.isArray(b)) {
    if (a.length !== b.length) return false;
    if (a.length >= LONG) return equalLong(a, b);
    // Lists of points and numbers are compared often, such as a trail of 160 points against
    // another, so two numbers are compared here without a call.
    for (let i = 0; i < a.length; i++) {
      const x = a[i];
      const y = b[i];
      if (typeof x === "number" && typeof y === "number" ? x !== y : !equal(x, y)) return false;
    }
    return true;
  }
  if (a instanceof Complex || b instanceof Complex) {
    const x = complex(a);
    const y = complex(b);
    return x.re === y.re && x.im === y.im;
  }
  if (a instanceof Ref && b instanceof Ref) return a.id === b.id;
  if (a instanceof FontParts && b instanceof FontParts) return equal(a.parts, b.parts);
  // Every other object is equal to itself alone (docs/spec/data-model.md, rule identity).
  return a === b;
}

/** Halves away from zero, on the number's shortest decimal form (reference.md, "Rounding"). */
export function roundHalfAway(x: number, decimals = 0): number {
  const [mantissa = "0", exp = "0"] = Math.abs(x).toExponential().split("e");
  const digits = mantissa.replace(".", "");
  // digits stand for 0.digits * 10^(e + 1); keep the ones before position e + 1 + decimals.
  const keep = Number(exp) + 1 + decimals;
  if (keep < 0) return 0;
  if (keep >= digits.length) return x;
  const head = digits.slice(0, keep).padEnd(keep, "0");
  const up = (digits.charCodeAt(keep) || 48) - 48 >= 5;
  const n = BigInt(head || "0") + (up ? 1n : 0n);
  const value = Number(`${n}e${-decimals}`);
  return x < 0 ? 0 - value : value;
}

/** The nearest int, halves away from 0. From 2^53 on it is the shortest decimal of x, and not its exact
 * binary value (docs/spec/evaluation.md, rule rounding). */
function roundToInt(x: number): number | bigint {
  const y = limit(roundHalfAway(x));
  if (Number.isSafeInteger(y)) return y;
  const [mantissa = "0", power] = y.toExponential().split("e");
  const [whole = "0", rest = ""] = mantissa.split(".");
  return BigInt(whole + rest.padEnd(Number(power), "0"));
}

/** v brought into the interval from lo up to hi: lo + ((v - lo) mod (hi - lo)), worked out exactly and
 * rounded once (docs/spec/types.md, rule modular-types). */
export function wrapInto(v: number, lo: number, hi: number): number {
  if (v >= lo && v < hi) return v;
  const w = toReal(wrap(v, lo, hi)) as number;
  // A value just below lo can round up to hi, which is not in the interval.
  return w >= hi ? lo : w;
}

function lerp(a: unknown, b: unknown, t: number): unknown {
  // An item of a list that is none (docs/spec/evaluation.md, none-propagates).
  if (a === null || b === null) return null;
  // Below 0 and above 1 it is one of the two colors itself, whose channels a mix does not keep when the
  // color is clear.
  if (typeof a === "string") return t < 0 ? a : t > 1 ? b : mix(a, b as string, t);
  if (Array.isArray(a)) {
    const bs = b as unknown[];
    // lerp of two lists of different lengths is none (docs/spec/evaluation.md).
    check(a.length === bs.length);
    return a.map((x, i) => lerp(x, bs[i], t));
  }
  return correct.between(a as number, b as number, t);
}

/** Transforms as [a b c d e f]: x' = a x + c y + e, y' = b x + d y + f; the first applies first. */
export function compose(...ts: Transform[]): Transform {
  // Reads compose transforms all the time, so this makes no arrays on the way.
  let a = 1;
  let b = 0;
  let c = 0;
  let d = 1;
  let e = 0;
  let f = 0;
  for (const t of ts) {
    const a2 = t[0]!;
    const b2 = t[1]!;
    const c2 = t[2]!;
    const d2 = t[3]!;
    const na = a2 * a + c2 * b;
    const nb = b2 * a + d2 * b;
    const nc = a2 * c + c2 * d;
    const nd = b2 * c + d2 * d;
    const ne = a2 * e + c2 * f + t[4]!;
    const nf = b2 * e + d2 * f + t[5]!;
    a = na;
    b = nb;
    c = nc;
    d = nd;
    e = ne;
    f = nf;
  }
  return [a, b, c, d, e, f];
}

export function invert(t: Transform): Transform {
  const [a, b, c, d, e, f] = t as [number, number, number, number, number, number];
  const det = a * d - b * c;
  return [d / det, -b / det, -c / det, a / det, (c * f - d * e) / det, (b * e - a * f) / det];
}

export function apply(t: Transform, [x, y]: Point): Point {
  const [a, b, c, d, e, f] = t as [number, number, number, number, number, number];
  return [a * x! + c * y! + e, b * x! + d * y! + f];
}

function between(x: unknown, lo: unknown, hi: unknown): unknown {
  if (Array.isArray(x)) return x.map((v, i) => between(v, (lo as Point)[i], (hi as Point)[i]));
  return Math.min(hi as number, Math.max(lo as number, x as number));
}

function extreme(pick: (...xs: number[]) => number, args: unknown[]): number {
  const one = args.length === 1 && Array.isArray(args[0]);
  const xs = one ? (args[0] as number[]) : args.flatMap((a) => (Array.isArray(a) ? (a as number[]) : [a as number]));
  check(xs.length > 0);
  return pick(...xs);
}

type Impl = (...args: unknown[]) => unknown;
const n = (f: (x: number) => number): Impl => (x) => limit(f(x as number));

/** Each built-in by its name in the reference. Collections are handled by the runtime. */
// More items than this is undefined: a figure has no use for them, and a page would hang.
export const RANGE_LIMIT = 1_000_000;

/**
 * (range start stop (gap g)), stop left out, or (range start stop (num n)), both ends included
 * (mtp-966), as the compiler folds it. Item k is start + k gap, so rounding does not add up.
 */
function range(start: number, stop: number, by: string, step: number): number[] {
  if (by === "num") {
    check(Number.isInteger(step) && step >= 0 && step <= RANGE_LIMIT);
    if (step === 1) return [start];
    const from = frac(start);
    const [n, d] = minus(frac(stop), from);
    return Array.from({ length: step }, (_, k) => once(plus(from, [n * BigInt(k), d * BigInt(step - 1)])));
  }
  check(step !== 0);
  const before = (x: number) => (step > 0 ? x < stop : x > stop);
  const item = (k: number) => correct.stepped(start, k, step);
  let n = Math.max(0, Math.ceil((stop - start) / step));
  check(n <= RANGE_LIMIT);
  while (n > 0 && !before(item(n - 1))) n--;
  while (before(item(n))) n++;
  return Array.from({ length: n }, (_, k) => item(k));
}

/** The mean of a list of points, [0, 0] for none: a polyline's position (mtp-4nt). */
export function pointsMean(points: number[][]): number[] {
  const n = Math.max(points.length, 1);
  return [0, 1].map((k) => points.reduce((s, p) => s + p[k]!, 0) / n);
}

export const BUILTINS: Record<string, Impl> = {
  "next-seed": (s) => nextSeed(s as number | bigint),
  "color-of": (s) => colorOf(s as string),
  range: (start, stop, by, step) => range(start as number, stop as number, by as string, step as number),
  "+": (...xs) => add(xs),
  "-": (...xs) => (xs.length === 1 ? negate(xs[0]) : add([xs[0], ...xs.slice(1).map(negate)])),
  "*": (...xs) => times(xs),
  "/": divide,
  "^": power,
  mod: (a, b) => mod(a as number, b as number),
  abs: (x) => (x instanceof Complex ? limit(correct.hypot(x.re, x.im)) : Math.abs(x as number)),
  // The number of a modular value as an ordinary number: the runtime holds it as that number.
  unwrap: (x) => x,
  // Math.sign gives -0 for -0; the compiler's fold gives 0.
  sign: (x) => ((x as number) > 0 ? 1 : (x as number) < 0 ? -1 : 0),
  "=": equal,
  "!=": (a, b) => !equal(a, b),
  "<": (a, b) => (a as number) < (b as number),
  "<=": (a, b) => (a as number) <= (b as number),
  ">": (a, b) => (a as number) > (b as number),
  ">=": (a, b) => (a as number) >= (b as number),
  not: (x) => !x,
  sqrt: (x) => {
    check((x as number) >= 0);
    return Math.sqrt(x as number);
  },
  round: (x) => roundToInt(x as number),
  places: (x, k) => limit(roundHalfAway(x as number, k as number)),
  floor: n(Math.floor),
  ceil: n(Math.ceil),
  exp: n(correct.exp),
  log: (x, b) => limit(defined(correct.log(x as number, b as number | undefined))),
  min: (...xs) => extreme(Math.min, xs),
  max: (...xs) => extreme(Math.max, xs),
  clamped: (x, lo, hi) => between(x, lo, hi),
  // A number or a point goes past its ends for a t outside the range 0 to 1, and a color stops at
  // them (docs/spec/builtins.md, rule number-functions).
  lerp: (a, b, t) => clamp(lerp(a, b, t as number)),
  ...Object.fromEntries(
    (
      "sin cos tan sec csc cot sind cosd tand secd cscd cotd asin acos atan asec acsc acot " + "asind acosd atand asecd acscd acotd"
    )
      .split(" ")
      .map((name) => {
        const f = (correct as unknown as Record<string, (x: number) => number | null>)[name]!;
        return [name, (x: unknown) => limit(defined(f(x as number)))];
      }),
  ),
  rad: n(correct.toDegrees),
  turn: n((x) => 360 * x),
  deg: n((x) => x),
  "to-rad": n(correct.toRadians),
  "to-turn": n((x) => x / 360),
  polar: (r, a) => clamp(correct.polar(r as number, a as number)),
  dist: (p, q) => {
    const [[ax, ay], [bx, by]] = [p, q] as [Point, Point];
    return limit(correct.dist(ax!, ay!, bx!, by!));
  },
  mix: (a, b, t) => mix(a as string, b as string, t as number),
  tint: (c, t) => mix(c as string, "#ffffffff", t as number),
  shade: (c, t) => mix(c as string, "#000000ff", t as number),
  rgb: (r, g, b, a) => colorFrom([r, g, b, a ?? 1] as number[]),
  "light-dark": (a, b) => lightDark(a as string, b as string),
};
