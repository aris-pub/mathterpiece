// Ints and ratios held exactly, as the compiler holds them (docs/spec/evaluation.md, rule
// number-types). An int is a number when its absolute value is below 2^53, where a binary64 number
// holds every int, and a bigint otherwise. A ratio whose denominator is 1 is that int, and any
// other ratio is a Ratio, in lowest terms. So two equal values are always held the same way, as
// the compiler's Fraction becomes an int when its denominator is 1 (mathterpiece/middle/numbers.py).

/** A ratio in lowest terms whose denominator is above 1. */
export class Ratio {
  constructor(
    readonly num: bigint,
    readonly den: bigint,
  ) {}

  // Code that reads numbers, such as a control or a movement, may meet a ratio target, and reads
  // it as the nearest real.
  valueOf(): number {
    return quotient(this.num, this.den);
  }

  toString(): string {
    return `${this.num}/${this.den}`;
  }
}

/**
 * An exact number: an int or a ratio. A number that is not a whole number stands for its own exact
 * value: a writer such as a slider may write a real to a ratio, which is then that real's value.
 */
export type Exact = number | bigint | Ratio;

/** Raised where an operation is undefined, such as a division by 0. */
export class NotDefined extends Error {}

const SAFE = 2n ** 53n;
/** The number limit for ints and ratios (docs/spec/evaluation.md, rule number-limit). */
const LIMIT = 10n ** 150n;

/** Whether a value is a bigint or a Ratio: an exact number that is not a JS number. */
export const isBig = (v: unknown): v is bigint | Ratio => typeof v === "bigint" || v instanceof Ratio;

/** An int, as a number when that holds it exactly. */
export function int(n: bigint): number | bigint {
  return n > -SAFE && n < SAFE ? Number(n) : n;
}

/** An int or a ratio from its .mtpc form: a number, or a string of digits beyond 2^53. */
export function readInt(v: unknown): number | bigint {
  return typeof v === "string" ? int(BigInt(v)) : (v as number);
}

/** A ratio from its .mtpc form, [numerator, denominator]. */
export function readRatio(v: unknown): Exact {
  const [n, d] = v as [unknown, unknown];
  return make(BigInt(n as number | string), BigInt(d as number | string));
}

/** The exact value of a value known to be an int or a ratio, with an int beyond 2^53 a bigint. */
export function toExact(v: unknown): unknown {
  if (typeof v === "number" && !Number.isSafeInteger(v) && Number.isInteger(v)) return BigInt(v);
  return v;
}

/** The nearest real, ties to the one whose last bit is 0. */
export function toReal(v: unknown): unknown {
  if (typeof v === "bigint") return Number(v);
  if (v instanceof Ratio) return v.valueOf();
  return v;
}

function gcd(a: bigint, b: bigint): bigint {
  if (a < 0n) a = -a;
  while (b !== 0n) [a, b] = [b, a % b];
  return a;
}

/** n / d in lowest terms, for d not 0. */
export function make(n: bigint, d: bigint): Exact {
  if (d < 0n) [n, d] = [-n, -d];
  const g = gcd(n, d);
  if (g !== 1n) [n, d] = [n / g, d / g];
  return d === 1n ? int(n) : new Ratio(n, d);
}

/** The numerator and the denominator of an exact number. */
export function parts(x: Exact): [bigint, bigint] {
  if (typeof x === "bigint") return [x, 1n];
  if (x instanceof Ratio) return [x.num, x.den];
  if (Number.isInteger(x)) return [BigInt(x), 1n];
  const [m, e] = exactOf(x);
  if (e >= 0) return [m << BigInt(e), 1n];
  // The mantissa keeps its trailing zeros, so the fraction is reduced here.
  const d = 1n << BigInt(-e);
  const g = gcd(m < 0n ? -m : m, d);
  return [m / g, d / g];
}

/** n / d clamped to the number limit (docs/spec/evaluation.md, rule number-limit). */
function clamped(n: bigint, d: bigint): Exact {
  // A quotient by a number below 0 has a denominator below 0.
  if (d < 0n) [n, d] = [-n, -d];
  if (n > LIMIT * d) return LIMIT;
  if (n < -LIMIT * d) return -LIMIT;
  return make(n, d);
}

const safe = (x: unknown): x is number => typeof x === "number" && Number.isSafeInteger(x);

/** The sum of several exact numbers, clamped once. */
export function add(xs: Exact[]): Exact {
  if (xs.length === 2 && safe(xs[0]) && safe(xs[1])) {
    // The sum of two ints below 2^53 is exact as a number whenever it is below 2^53 itself.
    const s = xs[0] + xs[1];
    if (Number.isSafeInteger(s)) return s;
  }
  let n = 0n;
  let d = 1n;
  for (const x of xs) {
    const [a, b] = parts(x);
    [n, d] = b === d ? [n + a, d] : [n * b + a * d, d * b];
  }
  return clamped(n, d);
}

/** The first argument minus the others, or minus the one argument, clamped once. */
export function subtract(xs: Exact[]): Exact {
  if (xs.length === 1) return add([negate(xs[0]!)]);
  return add([xs[0]!, ...xs.slice(1).map(negate)]);
}

function negate(x: Exact): Exact {
  if (typeof x === "number") return 0 - x;
  if (typeof x === "bigint") return int(-x);
  return new Ratio(-x.num, x.den);
}

/** The product of several exact numbers, clamped once. */
export function multiply(xs: Exact[]): Exact {
  if (xs.length === 2 && safe(xs[0]) && safe(xs[1])) {
    const p = xs[0] * xs[1];
    // 0 + turns a product of -0 into 0, since an int has no -0.
    if (Number.isSafeInteger(p)) return 0 + p;
  }
  let n = 1n;
  let d = 1n;
  for (const x of xs) {
    const [a, b] = parts(x);
    n *= a;
    d *= b;
  }
  return clamped(n, d);
}

export function divide(a: Exact, b: Exact): Exact {
  const [n1, d1] = parts(a);
  const [n2, d2] = parts(b);
  if (n2 === 0n) throw new NotDefined();
  return clamped(n1 * d2, d1 * n2);
}

/** The floor of n / d, for d above 0. */
function floorOf(n: bigint, d: bigint): bigint {
  const q = n / d;
  return n % d !== 0n && n < 0n ? q - 1n : q;
}

/** a - b × ⌊a / b⌋, with the sign of b, as Python's % gives it for two Fractions. */
export function mod(a: Exact, b: Exact): Exact {
  const [n1, d1] = parts(a);
  const [n2, d2] = parts(b);
  if (n2 === 0n) throw new NotDefined();
  // a / b = (n1 d2) / (d1 n2), with the denominator made positive for the floor.
  const [qn, qd] = d1 * n2 < 0n ? [-n1 * d2, -d1 * n2] : [n1 * d2, d1 * n2];
  const q = floorOf(qn, qd);
  return clamped(n1 * d2 - q * n2 * d1, d1 * d2);
}

/** a to the int power b, as mathterpiece/middle/numbers.py computes it. */
export function power(a: Exact, b: number | bigint): Exact {
  const [n, d] = parts(a);
  const k = BigInt(b);
  if (n === 0n) {
    if (k < 0n) throw new NotDefined();
    return k === 0n ? 1 : 0;
  }
  const odd = k % 2n !== 0n;
  if (n === d || n === -d) return n < 0n && odd ? -1 : 1;
  // A power this far from 0 lies past the number limit or rounds to 0, which the compiler gives
  // without working the power out.
  if (k > 10000n || k < -10000n) {
    const big = (n < 0n ? -n : n) > d;
    const sign = n < 0n && odd ? -1n : 1n;
    return (big && k > 0n) || (!big && k < 0n) ? int(sign * LIMIT) : 0;
  }
  return k >= 0n ? clamped(n ** k, d ** k) : clamped(d ** -k, n ** -k);
}

export function abs(x: Exact): Exact {
  return compare(x, 0) < 0 ? negate(x) : x;
}

/** -1, 0 or 1 as a is below, equal to or above b, compared exactly. */
export function compare(a: Exact, b: Exact): number {
  // JS compares two numbers, two bigints, or a number and a bigint by their exact values.
  if (!(a instanceof Ratio) && !(b instanceof Ratio)) return a < b ? -1 : a > b ? 1 : 0;
  const [n1, d1] = parts(a);
  const [n2, d2] = parts(b);
  const l = n1 * d2;
  const r = n2 * d1;
  return l < r ? -1 : l > r ? 1 : 0;
}

export function floor(x: Exact): Exact {
  const [n, d] = parts(x);
  return int(floorOf(n, d));
}

export function ceil(x: Exact): Exact {
  const [n, d] = parts(x);
  return int(-floorOf(-n, d));
}

/** The nearest int, halves away from 0 (docs/spec/evaluation.md, rule rounding). */
export function round(x: Exact): Exact {
  const [n, d] = parts(x);
  // ⌊x + 1/2⌋ for x at or above 0, and -⌊-x + 1/2⌋ below.
  return int(n >= 0n ? floorOf(2n * n + d, 2n * d) : -floorOf(-2n * n + d, 2n * d));
}

export function sign(x: Exact): Exact {
  return compare(x, 0);
}

/** The items lo, lo + gap and so on that are below hi, or above it for a gap below 0, and null for
 * more than most items (docs/spec/builtins.md, rule range-function). */
export function range(lo: Exact, hi: Exact, gap: Exact, most: number): Exact[] | null {
  const n = ceil(divide(subtract([hi, lo]), gap));
  if (compare(n, most) > 0) return null;
  return Array.from({ length: Math.max(Number(n), 0) }, (_, k) => add([lo, multiply([gap, k])]));
}

/** x brought into the interval from lo up to hi, hi left out. */
export function wrap(x: Exact, lo: Exact, hi: Exact): Exact {
  return add([lo, mod(subtract([x, lo]), subtract([hi, lo]))]);
}

/** The text of an exact number, as the compiler writes it with no format spec: N or N/D. */
export function text(x: Exact): string {
  if (typeof x === "number" && !Number.isInteger(x)) {
    const [n, d] = parts(x);
    return `${n}/${d}`;
  }
  return String(x);
}

// Binary64 numbers ------------------------------------------------------------------------

/** A finite binary64 number as m × 2^e, with m a whole number. */
export function exactOf(x: number): [bigint, number] {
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
export function nearest(m: bigint, e: number): number {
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

/** The binary64 number nearest to n / d, ties to the even one, for d above 0. */
export function quotient(n: bigint, d: bigint): number {
  if (n === 0n) return 0;
  const negative = n < 0n;
  const a = negative ? -n : n;
  // The quotient is worked out to at least 55 bits, and one more bit is set when there is a
  // remainder, which then rounds as the exact quotient does.
  const shift = Math.max(0, 55 - (a.toString(2).length - d.toString(2).length));
  const scaled = a << BigInt(shift);
  const q = scaled / d;
  const sticky = scaled % d === 0n ? 0n : 1n;
  const v = nearest((q << 1n) | sticky, -shift - 1);
  return negative ? -v : v;
}
