// The built-in functions (docs/reference.md "Functions" and "Operators"), as the compiler folds
// them (mathterpiece/builtins.py). A built-in called where it is undefined gives none (null):
// the compiler has already proved where that may happen and typed the result to allow it. Every
// result is clamped to the number limit (Rule number-limit, docs/spec/evaluation.md), so a result
// past the largest binary64 number is not none.
import { nextSeed } from "./random.ts";

export class Complex {
  constructor(
    readonly re: number,
    readonly im: number,
  ) {}
}

/** An object given as a value: a shape, a transition, an animation. */
export class Ref {
  constructor(readonly id: number) {}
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

/** x clamped to the number limit. A NaN has no exact value to clamp, so it is undefined. */
export function limit(x: number): number {
  check(!Number.isNaN(x));
  return x > LIMIT ? LIMIT : x < -LIMIT ? -LIMIT : x;
}

/** Each number of a value clamped: a number, each part of a complex, each number of a list. */
export function clamp(v: unknown): unknown {
  if (typeof v === "number") return limit(v);
  if (v instanceof Complex) return new Complex(limit(v.re), limit(v.im));
  if (Array.isArray(v)) return v.map(clamp);
  return v;
}

function finiteValue(v: unknown): boolean {
  if (typeof v === "number") return Number.isFinite(v);
  if (v instanceof Complex) return Number.isFinite(v.re) && Number.isFinite(v.im);
  return true;
}

const bits = new DataView(new ArrayBuffer(8));

/** x as m * 2^e with m from 0.5 up to 1, as C's frexp gives it. */
export function frexp(x: number): [number, number] {
  if (x === 0 || !Number.isFinite(x)) return [x, 0];
  let shift = 0;
  bits.setFloat64(0, x);
  if (((bits.getUint16(0) >> 4) & 0x7ff) === 0) {
    // A subnormal number has no exponent bits to read, so it is first scaled into the normal ones.
    shift = 64;
    bits.setFloat64(0, x * 2 ** 64);
  }
  const high = bits.getUint16(0);
  const e = ((high >> 4) & 0x7ff) - 1022;
  bits.setUint16(0, (high & 0x800f) | (1022 << 4));
  return [bits.getFloat64(0), e - shift];
}

/** m * 2^e, rounded once, as C's ldexp gives it, for m from 0.5 up to 1 or 0. */
export function ldexp(m: number, e: number): number {
  if (e > 1023) return e > 2100 ? m * Infinity : m * 2 ** 1023 * 2 ** (e - 1023);
  // Below the normal numbers, m is first scaled to a normal number, which is exact, so that the
  // last step is the only one that rounds.
  if (e < -1022) return e < -2043 ? m * 0 : m * 2 ** (e + 1022) * 2 ** -1022;
  return m * 2 ** e;
}

/**
 * The product from left to right, with the binary exponent kept apart from the mantissas, as
 * mathterpiece/builtins.py computes it. A step of the plain product past the largest binary64
 * number gives an infinity, which no later factor can bring back within the number limit.
 */
export function scaledProduct(xs: unknown[]): unknown {
  if (!xs.some((x) => x instanceof Complex)) {
    let m = 1;
    let e = 0;
    for (const x of xs) {
      const [f, k] = frexp(x as number);
      const [g, j] = frexp(m * f);
      m = g;
      e += k + j;
    }
    return ldexp(m, e);
  }
  let re = 1;
  let im = 0;
  let e = 0;
  for (const x of xs) {
    const c = complex(x);
    const k = frexp(Math.max(Math.abs(c.re), Math.abs(c.im)))[1];
    const a = ldexpAny(c.re, -k);
    const b = ldexpAny(c.im, -k);
    [re, im] = [re * a - im * b, re * b + im * a];
    const j = frexp(Math.max(Math.abs(re), Math.abs(im)))[1];
    re = ldexpAny(re, -j);
    im = ldexpAny(im, -j);
    e += k + j;
  }
  return new Complex(ldexpAny(re, e), ldexpAny(im, e));
}

/** ldexp for any number: its mantissa and exponent are split first. */
function ldexpAny(x: number, e: number): number {
  const [m, k] = frexp(x);
  return ldexp(m, k + e);
}

function complex(x: unknown): Complex {
  return x instanceof Complex ? x : new Complex(x as number, 0);
}

function isComplex(a: unknown, b: unknown): boolean {
  return a instanceof Complex || b instanceof Complex;
}

// The angles whose sine, tangent and cotangent are exact, looked up, since Math.sin(Math.PI) is
// 1.2e-16 and not 0 (docs/spec/evaluation.md, rule correctly-rounded-reals). The compiler folds
// these functions the same way (mathterpiece/builtins.py), so a value is the same at both times.
const EXACT_SIN = new Map([[0, 0], [30, 0.5], [90, 1], [150, 0.5], [180, 0], [210, -0.5], [270, -1], [330, -0.5]]);
const EXACT_TAN = new Map([[0, 0], [45, 1], [135, -1], [180, 0], [225, 1], [315, -1]]);
const EXACT_COT = new Map([[45, 1], [90, 0], [135, -1], [225, 1], [270, 0], [315, -1]]);
const EXACT_ASIN = new Map([[0, 0], [0.5, 30], [-0.5, 330], [1, 90], [-1, 270]]);
const EXACT_ACOS = new Map([[1, 0], [0.5, 60], [0, 90], [-0.5, 120], [-1, 180]]);
const EXACT_ATAN = new Map([[0, 0], [1, 45], [-1, 315]]);
const EXACT_ACOT = new Map([[0, 90], [1, 45], [-1, 135]]);
const DEG_TO_RAD = Math.PI / 180;
const RAD_TO_DEG = 180 / Math.PI;

/** deg brought into [0, 360); % on two numbers is exact. */
function turn(deg: number): number {
  let r = deg % 360;
  if (r < 0) r += 360;
  return r >= 360 || Object.is(r, -0) ? 0 : r;
}

export function mod(a: number, b: number): number {
  check(b !== 0);
  return a - b * Math.floor(a / b);
}

export function sind(deg: number): number {
  let r = turn(deg);
  const exact = EXACT_SIN.get(r);
  if (exact !== undefined) return exact;
  // Each step is exact, so the sine is taken of an angle from 0 to 45 degrees, or the cosine of
  // one from 0 to 45, where the conversion to radians loses the least.
  let sign = 1;
  if (r >= 180) [r, sign] = [r - 180, -1];
  if (r > 90) r = 180 - r;
  return sign * (r > 45 ? Math.cos((90 - r) * DEG_TO_RAD) : Math.sin(r * DEG_TO_RAD));
}

export function cosd(deg: number): number {
  return sind(turn(turn(deg) + 90));
}

function tand(deg: number): number {
  const r = turn(deg);
  return EXACT_TAN.get(r) ?? ratio(sind(r), cosd(r));
}

function cotd(deg: number): number {
  const r = turn(deg);
  return EXACT_COT.get(r) ?? ratio(cosd(r), sind(r));
}

// The inverse functions in degrees evaluate to an angle, from 0 up to 360.
const inverse = (table: Map<number, number>, f: (x: number) => number) => (x: number) => table.get(x) ?? turn(f(x) * RAD_TO_DEG);

function ratio(a: number, b: number): number {
  check(b !== 0);
  return a / b;
}

function inUnit(x: number): number {
  check(x >= -1 && x <= 1);
  return x;
}

function arc(x: number): number {
  check(Math.abs(x) >= 1);
  return 1 / x;
}

const D = (x: number) => x * RAD_TO_DEG;

// add and multiply give the result before it is clamped: an operation with several arguments is
// one operation, and is clamped once.
function add(a: unknown, b: unknown): unknown {
  if (Array.isArray(a)) return a.map((x, i) => add(x, (b as unknown[])[i]));
  if (isComplex(a, b)) {
    const x = complex(a);
    const y = complex(b);
    return new Complex(x.re + y.re, x.im + y.im);
  }
  return (a as number) + (b as number);
}

function negate(a: unknown): unknown {
  if (Array.isArray(a)) return a.map(negate);
  if (a instanceof Complex) return new Complex(-a.re, -a.im);
  return -(a as number);
}

function multiply(a: unknown, b: unknown): unknown {
  // A number times a point or a list multiplies each item.
  if (Array.isArray(a) && !Array.isArray(b)) return a.map((x) => multiply(x, b));
  if (Array.isArray(b) && !Array.isArray(a)) return b.map((x) => multiply(a, x));
  if (Array.isArray(a)) return a.map((x, i) => multiply(x, (b as unknown[])[i]));
  if (isComplex(a, b)) {
    const x = complex(a);
    const y = complex(b);
    return new Complex(x.re * y.re - x.im * y.im, x.re * y.im + x.im * y.re);
  }
  return (a as number) * (b as number);
}

/** The product of the arguments, item by item for points and lists, clamped once. */
// A finite binary64 number as m × 2^e, with m a whole number, so that sums and products of
// several numbers are worked out exactly and rounded once, as the compiler folds them
// (docs/spec/evaluation.md, rule correctly-rounded-reals).
function exactOf(x: number): [bigint, number] {
  const view = new DataView(new ArrayBuffer(8));
  view.setFloat64(0, x);
  const hi = view.getUint32(0);
  const lo = view.getUint32(4);
  const sign = hi >>> 31 ? -1n : 1n;
  const exp = (hi >>> 20) & 0x7ff;
  const frac = (BigInt(hi & 0xfffff) << 32n) | BigInt(lo);
  if (exp === 0) return [sign * frac, -1074];
  return [sign * ((1n << 52n) | frac), exp - 1075];
}

/** The binary64 number nearest to m × 2^e, ties to the even one. */
function nearest(m: bigint, e: number): number {
  if (m === 0n) return 0;
  const negative = m < 0n;
  let a = negative ? -m : m;
  const bits = a.toString(2).length;
  // The shift that leaves 53 bits, or fewer for a number below the smallest normal one.
  let shift = Math.max(bits - 53, -1074 - e);
  if (shift > 0) {
    const rest = a & ((1n << BigInt(shift)) - 1n);
    const half = 1n << BigInt(shift - 1);
    a >>= BigInt(shift);
    if (rest > half || (rest === half && (a & 1n) === 1n)) a += 1n;
    e += shift;
    shift = 0;
  }
  const v = Number(a) * 2 ** e;
  return negative ? -v : v;
}

function exactProduct(xs: number[]): number {
  let m = 1n;
  let e = 0;
  for (const x of xs) {
    const [f, k] = exactOf(x);
    m *= f;
    e += k;
  }
  return nearest(m, e);
}

function exactSum(xs: number[]): number {
  const parts = xs.map(exactOf);
  const low = Math.min(...parts.map(([, k]) => k));
  let m = 0n;
  for (const [f, k] of parts) m += f << BigInt(k - low);
  return nearest(m, low);
}

/** The sum, the difference or the product of several finite reals, exact and rounded once. */
export function exactly(name: "+" | "-" | "*", xs: number[]): number {
  if (name === "*") return exactProduct(xs);
  return exactSum(name === "+" ? xs : [xs[0]!, ...xs.slice(1).map((x) => -x)]);
}

const allFinite = (xs: unknown[]): xs is number[] => xs.every((x) => typeof x === "number" && Number.isFinite(x));

export function times(xs: unknown[]): unknown {
  const list = xs.find((x) => Array.isArray(x)) as unknown[] | undefined;
  if (list) return list.map((_, i) => times(xs.map((x) => (Array.isArray(x) ? x[i] : x))));
  if (xs.length > 1 && allFinite(xs)) return clamp(exactProduct(xs));
  let v = xs[0];
  for (let i = 1; i < xs.length; i++) v = multiply(v, xs[i]);
  return clamp(finiteValue(v) ? v : scaledProduct(xs));
}

function divide(a: unknown, b: unknown): unknown {
  if (isComplex(a, b)) {
    const x = complex(a);
    const y = complex(b);
    const d = y.re * y.re + y.im * y.im;
    check(d !== 0);
    return clamp(new Complex((x.re * y.re + x.im * y.im) / d, (x.im * y.re - x.re * y.im) / d));
  }
  return limit(ratio(a as number, b as number));
}

function power(a: unknown, b: unknown): unknown {
  if (isComplex(a, b)) {
    const x = complex(a);
    const y = complex(b);
    const r = Math.hypot(x.re, x.im);
    check(r !== 0 || y.re > 0);
    if (r === 0) return new Complex(0, 0);
    const theta = Math.atan2(x.im, x.re);
    const lnr = Math.log(r);
    const lnm = y.re * lnr - y.im * theta;
    const m = Math.exp(lnm);
    const angle = y.im * lnr + y.re * theta;
    if (Number.isFinite(m)) return clamp(new Complex(m * Math.cos(angle), m * Math.sin(angle)));
    // Past the largest binary64 number, each part is found from its logarithm, so that a part
    // that is exactly 0 stays 0, as mathterpiece/builtins.py computes it.
    const part = (t: number) => (t === 0 ? 0 : Math.sign(t) * Math.exp(lnm + Math.log(Math.abs(t))));
    return clamp(new Complex(part(Math.cos(angle)), part(Math.sin(angle))));
  }
  const x = a as number;
  const y = b as number;
  check(!(x === 0 && y < 0));
  check(!(x < 0 && !Number.isInteger(y)));
  return limit(x ** y);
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
  if (typeof a === "object" && typeof b === "object") return JSON.stringify(a) === JSON.stringify(b);
  return a === b;
}

/** Halves away from zero, on the number's shortest decimal form (reference.md, "Rounding"). */
export function roundHalfAway(x: number, decimals = 0): number {
  const [mantissa = "0", exp = "0"] = Math.abs(x).toExponential().split("e");
  const digits = mantissa.replace(".", "");
  // digits stand for 0.digits * 10^(e + 1); keep the ones before position e + 1 + decimals.
  const keep = Number(exp) + 1 + decimals;
  if (keep < 0) return x < 0 ? -0 : 0;
  const head = digits.slice(0, keep).padEnd(keep, "0");
  const up = (digits.charCodeAt(keep) || 48) - 48 >= 5;
  const n = BigInt(head || "0") + (up ? 1n : 0n);
  const value = Number(`${n}e${-decimals}`);
  return x < 0 ? -value : value;
}

/** v brought into [lo, hi), for a value whose type wraps (docs/type-system.md, 5.b). */
export function wrapInto(v: number, lo: number, hi: number): number {
  const w = hi - lo;
  const r = (((v - lo) % w) + w) % w;
  // A value just below lo can round up to the whole width.
  return lo + (r >= w ? 0 : r);
}

function lerp(a: unknown, b: unknown, t: number): unknown {
  // A color that is none is the transparent color (docs/spec/builtins.md, number-functions).
  if (typeof a === "string" || typeof b === "string") return mix((a ?? "#00000000") as string, (b ?? "#00000000") as string, t);
  if (Array.isArray(a)) {
    const bs = b as unknown[];
    // lerp of two lists of different lengths is none (docs/spec/evaluation.md).
    check(a.length === bs.length);
    return a.map((x, i) => lerp(x, bs[i], t));
  }
  return (a as number) + ((b as number) - (a as number)) * t;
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

const LIGHT_DARK = "light-dark(";

/** A color's value on a light page; one with no dark value of its own is the same in both. */
export function light(color: string): string {
  return color.startsWith(LIGHT_DARK) ? color.slice(LIGHT_DARK.length, color.indexOf(",")) : color;
}

/** A color's value on a dark page. */
export function dark(color: string): string {
  return color.startsWith(LIGHT_DARK) ? color.slice(color.indexOf(",") + 2, -1) : color;
}

/** a on a light page and b on a dark one, written as CSS's light-dark() so the page's
 * color-scheme picks; one color when the two are the same, so equal colors are written alike. */
export function lightDark(a: string, b: string): string {
  const [l, d] = [light(a), dark(b)];
  return l === d ? l : `${LIGHT_DARK}${l}, ${d})`;
}

/** t of the way from a to b, as CSS color-mix in sRGB computes it: with premultiplied alpha.
 * Each mode is mixed on its own. */
export function mix(a: string, b: string, t: number): string {
  if (a.startsWith(LIGHT_DARK) || b.startsWith(LIGHT_DARK)) {
    return lightDark(mixOne(light(a), light(b), t), mixOne(dark(a), dark(b), t));
  }
  return mixOne(a, b, t);
}

function mixOne(a: string, b: string, t: number): string {
  // Worked out exactly, with t = p / q, so that each channel is rounded once, halves up, as the
  // compiler mixes (docs/spec/builtins.md, rule color-functions).
  const byte = (c: string, k: number) => BigInt(c === "none" ? 0 : Number.parseInt(c.slice(k, k + 2), 16));
  const [m, e] = exactOf(t);
  const [p, q] = e >= 0 ? [m << BigInt(e), 1n] : [m, 1n << BigInt(-e)];
  const wa = byte(a, 7) * (q - p);
  const wb = byte(b, 7) * p;
  const weight = wa + wb;
  if (weight === 0n) return "#00000000";
  const halfUp = (n: bigint, d: bigint) => Number((2n * n + d) / (2n * d));
  const hex = (v: number) => v.toString(16).padStart(2, "0");
  const rgb = [1, 3, 5].map((k) => halfUp(byte(a, k) * wa + byte(b, k) * wb, weight));
  return `#${rgb.map(hex).join("")}${hex(halfUp(weight, q))}`;
}

function extreme(pick: (...xs: number[]) => number, args: unknown[]): number {
  const one = args.length === 1 && Array.isArray(args[0]);
  const xs = one ? (args[0] as number[]) : args.flatMap((a) => (Array.isArray(a) ? (a as number[]) : [a as number]));
  check(xs.length > 0);
  return pick(...xs);
}

function log(x: number, base?: number): number {
  check(x > 0);
  if (base === undefined) return Math.log(x);
  check(base > 0 && base !== 1);
  return Math.log(x) / Math.log(base);
}

type Impl = (...args: unknown[]) => unknown;
const n = (f: (x: number) => number): Impl => (x) => limit(f(x as number));

/** Each built-in by its name in the reference. Collections are handled by the runtime. */
// More items than this is undefined: a figure has no use for them, and a page would hang.
const RANGE_LIMIT = 1_000_000;

/**
 * (range start stop (gap g)), stop left out, or (range start stop (num n)), both ends included
 * (mtp-966), as the compiler folds it. Item k is start + k gap, so rounding does not add up.
 */
function range(start: number, stop: number, by: string, step: number): number[] {
  if (by === "num") {
    check(Number.isInteger(step) && step >= 0 && step <= RANGE_LIMIT);
    if (step === 1) return [start];
    return Array.from({ length: step }, (_, k) => (k === step - 1 ? stop : start + (k * (stop - start)) / (step - 1)));
  }
  check(step !== 0);
  const before = (x: number) => (step > 0 ? x < stop : x > stop);
  let n = Math.max(0, Math.ceil((stop - start) / step));
  check(n <= RANGE_LIMIT);
  while (n > 0 && !before(start + (n - 1) * step)) n--;
  while (before(start + n * step)) n++;
  return Array.from({ length: n }, (_, k) => start + k * step);
}

/** The mean of a list of points, [0, 0] for none: a polyline's position (mtp-4nt). */
export function pointsMean(points: number[][]): number[] {
  const n = Math.max(points.length, 1);
  return [0, 1].map((k) => points.reduce((s, p) => s + p[k]!, 0) / n);
}

export const BUILTINS: Record<string, Impl> = {
  "next-seed": (s) => nextSeed(s as number),
  "points-mean": (ps) => pointsMean(ps as number[][]),
  range: (start, stop, by, step) => range(start as number, stop as number, by as string, step as number),
  "+": (...xs) => clamp(xs.length === 1 ? xs[0] : xs.length > 2 && allFinite(xs) ? exactSum(xs) : xs.reduce(add)),
  "-": (...xs) => clamp(xs.length === 1 ? negate(xs[0]) : xs.reduce((a, b) => add(a, negate(b)))),
  "*": (...xs) => times(xs),
  "/": divide,
  "^": power,
  mod: (a, b) => mod(a as number, b as number),
  abs: (x) => (x instanceof Complex ? limit(Math.hypot(x.re, x.im)) : Math.abs(x as number)),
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
  round: (x, decimals) => limit(roundHalfAway(x as number, (decimals as number | undefined) ?? 0)),
  floor: n(Math.floor),
  ceil: n(Math.ceil),
  exp: n(Math.exp),
  log: (x, b) => limit(log(x as number, b as number | undefined)),
  min: (...xs) => extreme(Math.min, xs),
  max: (...xs) => extreme(Math.max, xs),
  lerp: (a, b, t) => {
    if (t === null) return null;
    const u = Math.min(Math.max(t as number, 0), 1);
    if ((a === null || b === null) && typeof a !== "string" && typeof b !== "string") return null;
    return clamp(lerp(a, b, u));
  },
  sin: n(Math.sin),
  cos: n(Math.cos),
  tan: n(Math.tan),
  sec: n((x) => ratio(1, Math.cos(x))),
  csc: n((x) => ratio(1, Math.sin(x))),
  cot: n((x) => ratio(Math.cos(x), Math.sin(x))),
  asin: n((x) => Math.asin(inUnit(x))),
  acos: n((x) => Math.acos(inUnit(x))),
  atan: n(Math.atan),
  acot: n((x) => Math.PI / 2 - Math.atan(x)),
  asec: n((x) => Math.acos(arc(x))),
  acsc: n((x) => Math.asin(arc(x))),
  sind: n(sind),
  cosd: n(cosd),
  tand: n(tand),
  secd: n((x) => ratio(1, cosd(x))),
  cscd: n((x) => ratio(1, sind(x))),
  cotd: n(cotd),
  asind: n((x) => inverse(EXACT_ASIN, Math.asin)(inUnit(x))),
  acosd: n((x) => inverse(EXACT_ACOS, Math.acos)(inUnit(x))),
  atand: n(inverse(EXACT_ATAN, Math.atan)),
  acotd: n((x) => EXACT_ACOT.get(x) ?? 90 - Math.atan(x) * RAD_TO_DEG),
  asecd: n((x) => inverse(EXACT_ACOS, Math.acos)(arc(x))),
  acscd: n((x) => inverse(EXACT_ASIN, Math.asin)(arc(x))),
  rad: n(D),
  turn: n((x) => 360 * x),
  deg: n((x) => x),
  "to-rad": n((x) => (x * Math.PI) / 180),
  "to-turn": n((x) => x / 360),
  polar: (r, a) => clamp([(r as number) * cosd(a as number), (r as number) * sind(a as number)]),
  "to-polar": (p) => {
    const [x = 0, y = 0] = p as Point;
    check(x !== 0 || y !== 0);
    return [limit(Math.hypot(x, y)), D(Math.atan2(y, x))];
  },
  dist: (p, q) => limit(Math.hypot(...(p as Point).map((x, i) => x - (q as Point)[i]!))),
  rotate: (deg) => {
    const c = cosd(deg as number);
    const s = sind(deg as number);
    return [c, s, -s, c, 0, 0];
  },
  scale: (sx, sy) => [sx, 0, 0, sy ?? sx, 0, 0],
  translate: (dx, dy) => [1, 0, 0, 1, dx, dy],
  transform: (...ts) => compose(...(ts as Transform[])),
  mix: (a, b, t) => mix(a as string, b as string, t as number),
  lighten: (c, t) => mix(c as string, "#ffffffff", t as number),
  darken: (c, t) => mix(c as string, "#000000ff", t as number),
  "light-dark": (a, b) => lightDark(a as string, b as string),
};
