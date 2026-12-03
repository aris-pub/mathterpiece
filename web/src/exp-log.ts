// exp and log as the compiler folds them (mathterpiece/middle/evaluate.py): the exact value is
// rounded to 60 significant decimal digits, ties to even, as Python's Decimal rounds exp and ln,
// and that decimal is then rounded to the nearest binary64 number. Math.exp and Math.log are not
// correctly rounded, and differ from that result in the last bit for some arguments
// (docs/spec/evaluation.md, rule correctly-rounded-reals).
//
// Each value is worked out in fixed point with w bits after the point, together with a bound on
// its error. When the two ends of that interval round to the same 60 digits, those are the digits
// of the exact value. Otherwise w is doubled and the value worked out again.
import { exactOf, quotient } from "./exact.ts";

const DIGITS = 60;
const TEN_60 = 10n ** BigInt(DIGITS);
const TEN_59 = TEN_60 / 10n;
const START = 320;

/** A decimal m × 10^q, with m of 60 digits or 0. */
type Decimal = [bigint, number];

const bitLength = (n: bigint): number => (n === 0n ? 0 : (n < 0n ? -n : n).toString(2).length);

/** n / d rounded to 60 significant decimal digits, ties to even, for d above 0. */
function round60(n: bigint, d: bigint): Decimal {
  if (n === 0n) return [0n, 0];
  const negative = n < 0n;
  const a = negative ? -n : n;
  // t with 10^t ≤ a / d < 10^(t + 1), first estimated from the bit lengths.
  let t = Math.floor((bitLength(a) - bitLength(d)) * Math.LOG10E * Math.LN2);
  const atLeast = (k: number) => (k >= 0 ? a >= d * 10n ** BigInt(k) : a * 10n ** BigInt(-k) >= d);
  while (!atLeast(t)) t--;
  while (atLeast(t + 1)) t++;
  const k = DIGITS - 1 - t;
  const [num, den] = k >= 0 ? [a * 10n ** BigInt(k), d] : [a, d * 10n ** BigInt(-k)];
  let m = num / den;
  const twice = 2n * (num % den);
  if (twice > den || (twice === den && m % 2n === 1n)) m += 1n;
  let q = -k;
  if (m === TEN_60) [m, q] = [TEN_59, q + 1];
  return [negative ? -m : m, q];
}

/** The binary64 number nearest to a decimal. */
function toDouble([m, q]: Decimal): number {
  return q >= 0 ? Number(m * 10n ** BigInt(q)) : quotient(m, 10n ** BigInt(-q));
}

/** The 60 digits of Y / 2^shift, given that the exact value lies within E / 2^shift of it, or null
 * when the two ends of that interval round to different digits. shift may be below 0. */
function digitsOf(y: bigint, error: bigint, shift: number): Decimal | null {
  const den = shift >= 0 ? 1n << BigInt(shift) : 1n;
  const scale = shift >= 0 ? 1n : 1n << BigInt(-shift);
  const lo = round60((y - error) * scale, den);
  const hi = round60((y + error) * scale, den);
  return lo[0] === hi[0] && lo[1] === hi[1] ? lo : null;
}

/** atanh(1 / k) × 2^w, for k above 1, and the number of terms summed. Each term is off by less
 * than 3 units of the last place, and the terms left out add up to less than 1. */
function atanhInverse(k: bigint, w: number): [bigint, number] {
  let power = (1n << BigInt(w)) / k;
  const k2 = k * k;
  let sum = 0n;
  let terms = 0;
  for (let j = 1n; power !== 0n; j += 2n) {
    sum += power / j;
    power /= k2;
    terms++;
  }
  return [sum, terms];
}

const ln2s = new Map<number, [bigint, number]>();

/** ln 2 × 2^w, as 2 atanh(1/3), with a bound on its error in units of the last place. */
function ln2(w: number): [bigint, number] {
  let v = ln2s.get(w);
  if (!v) {
    const [s, terms] = atanhInverse(3n, w);
    v = [2n * s, 2 * (3 * terms + 1)];
    ln2s.set(w, v);
  }
  return v;
}

/** The natural logarithm of x above 0, worked out to w bits after the point, with a bound on its
 * error in units of the last place. */
function lnFixed(x: number, w: number): [bigint, number] {
  const [m, e] = exactOf(x);
  // x = y × 2^k with y = m / D from 1/√2 up to √2, so that z = (y - 1) / (y + 1) is small.
  let b = bitLength(m);
  if (2n * m * m < 1n << BigInt(2 * b)) b -= 1;
  const k = e + b;
  const D = 1n << BigInt(b);
  const W = BigInt(w);
  const z = ((m - D) << W) / (m + D);
  const z2 = (z * z) >> W;
  // ln y = 2 atanh z, the sum of 2 z^(2j + 1) / (2j + 1).
  let sum = 0n;
  let power = z;
  let terms = 0;
  for (let j = 1n; power !== 0n && power !== -1n; j += 2n) {
    sum += power / j;
    power = (power * z2) >> W;
    terms++;
  }
  const [l2, l2Error] = ln2(w);
  return [2n * sum + BigInt(k) * l2, 2 * (4 * terms + 4) + Math.abs(k) * l2Error + 2];
}

/** The 60 digits of ln x, for x above 0 and not 1. */
function ln60(x: number): Decimal {
  for (let w = START; ; w *= 2) {
    const [y, error] = lnFixed(x, w);
    const digits = digitsOf(y, BigInt(error), w);
    if (digits) return digits;
  }
}

/** ln x, or ln x / ln base, as the compiler folds it, and undefined where log is undefined. */
export function log(x: number, base?: number): number | undefined {
  if (!(x > 0)) return undefined;
  if (base !== undefined && (!(base > 0) || base === 1)) return undefined;
  // ln 1 is 0, and Decimal gives 0 divided by a negative logarithm the sign of the divisor.
  if (x === 1) return base !== undefined && base < 1 ? -0 : 0;
  const lx = ln60(x);
  if (base === undefined) return toDouble(lx);
  const lb = ln60(base);
  // The quotient of the two decimals, rounded to 60 digits, as Decimal divides.
  const [n, d] = [lx[0] * 10n ** BigInt(Math.max(lx[1] - lb[1], 0)), lb[0] * 10n ** BigInt(Math.max(lb[1] - lx[1], 0))];
  const [m, q] = d < 0n ? round60(-n, -d) : round60(n, d);
  return toDouble([m, q]);
}

/** e^x as the compiler folds it, before it is clamped to the number limit. */
export function exp(x: number): number {
  if (x === 0) return 1;
  // e^-800 is far below half the smallest binary64 number above 0.
  if (x < -800) return 0;
  // At 60 digits e^x is above the largest binary64 number from about 709.79 on.
  if (x > 710) return Infinity;
  const n = Math.round(x / Math.LN2);
  for (let w = START; ; w *= 2) {
    const W = BigInt(w);
    const [m, e] = exactOf(x);
    const X = e + w >= 0 ? m << BigInt(e + w) : m >> BigInt(-(e + w));
    const [l2, l2Error] = ln2(w);
    // x = n ln 2 + r, and e^r = (e^(r / 2^8))^(2^8), so that the series has few terms.
    const r = (X - BigInt(n) * l2) >> 8n;
    const rError = (1 + Math.abs(n) * l2Error) / 256 + 2;
    const one = 1n << W;
    let sum = one;
    let term = one;
    let terms = 0;
    for (let j = 1n; term !== 0n && term !== -1n; j++) {
      term = (term * r) / (j << W);
      sum += term;
      terms++;
    }
    for (let i = 0; i < 8; i++) sum = (sum * sum) >> W;
    // e^r is below 1.5, so each squaring at most triples the error, and the 8 together multiply it
    // by less than 2^8 × 1.5.
    const error = Math.ceil(400 * (rError * 1.5 + 2 * terms + 2) + 400);
    const digits = digitsOf(sum, BigInt(error), w - n);
    if (digits) return toDouble(digits);
  }
}

