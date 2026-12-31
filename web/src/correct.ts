// The functions on reals, correctly rounded (docs/spec/evaluation.md, rule correctly-rounded-reals):
// each result is the binary64 number nearest to the exact value. mathterpiece/middle/correct.py
// computes the same functions when folding, with the same steps.
//
// A value is worked out in fixed point, as a whole number of units of 2^-w with a bound on its error.
// When both ends of that interval round to one binary64 number, that number is the result. Otherwise
// w is doubled. The exact value of a transcendental function at a rational argument other than the
// ones tested for below is never halfway between two binary64 numbers, so this ends.
//
// The sines and cosines of a figure are computed for hundreds of points in a frame, so each is first
// computed with pairs of binary64 numbers, whose result is kept when its error cannot change it.
import { exactOf, nearest, quotient } from "./exact.ts";

/** A fraction, whose denominator is above 0. */
type Frac = readonly [bigint, bigint];
/** A point whose coordinates are exact. */
export type ExactPoint = readonly [Frac, Frac];
/** A value and a bound on its error, both in units of 2^-w for the w at hand. */
type Approx = readonly [bigint, bigint];
/** The two ends of an interval that holds the exact value, or null when w is too small to tell. */
type Ends = readonly [Frac, Frac] | null;

const START = 96;
// With this many correct bits and no decision, the value is a binary64 number or halfway between two.
const DECIDED = 1200n;

const abs = (x: bigint): bigint => (x < 0n ? -x : x);
const max = (x: bigint, y: bigint): bigint => (x > y ? x : y);
const bitLength = (x: bigint): number => (x === 0n ? 0 : abs(x).toString(2).length);
const pow2 = (k: number): bigint => 1n << BigInt(k);

/** The quotient rounded down, where / rounds toward 0. */
function floorDiv(a: bigint, b: bigint): bigint {
  const q = a / b;
  return a % b !== 0n && a < 0n !== b < 0n ? q - 1n : q;
}

/** n / d rounded to the nearest whole number. */
const roundDiv = (n: bigint, d: bigint): bigint => floorDiv(2n * n + d, 2n * d);

function root(n: bigint): bigint {
  if (n < 2n) return n;
  let x = pow2(Math.ceil(bitLength(n) / 2));
  for (;;) {
    const y = (x + n / x) >> 1n;
    if (y >= x) return x;
    x = y;
  }
}

/** A finite binary64 number as a fraction. */
export function frac(x: number): Frac {
  // exactOf gives 0 the denominator 2^1074, which every sum with it would then have.
  if (x === 0) return [0n, 1n];
  const [m, e] = exactOf(x);
  return e >= 0 ? [m << BigInt(e), 1n] : [m, pow2(-e)];
}

const over = (n: bigint, d: bigint): Frac => (d < 0n ? [-n, -d] : [n, d]);
const times = (a: Frac, b: Frac): Frac => [a[0] * b[0], a[1] * b[1]];
const plus = (a: Frac, b: Frac): Frac => [a[0] * b[1] + b[0] * a[1], a[1] * b[1]];
const minus = (a: Frac, b: Frac): Frac => [a[0] * b[1] - b[0] * a[1], a[1] * b[1]];
const less = (a: Frac, b: Frac): boolean => a[0] * b[1] < b[0] * a[1];
const equal = (a: Frac, b: Frac): boolean => a[0] * b[1] === b[0] * a[1];
const size = (a: Frac): Frac => [abs(a[0]), a[1]];
const log2 = (a: Frac): number => bitLength(a[0]) - bitLength(a[1]);
const toNumber = (a: Frac): number => quotient(a[0], a[1]) + 0;
const fixed = (a: Frac, w: number): bigint => floorDiv(a[0] << BigInt(w), a[1]);

function rounded(ends: (w: number) => Ends): number {
  for (let w = START; ; w *= 2) {
    const found = ends(w);
    if (!found) continue;
    const [lo, hi] = found;
    const [a, b] = [toNumber(lo), toNumber(hi)];
    if (a === b) return a;
    const sum = plus(lo, hi);
    const width = minus(hi, lo);
    if (sum[0] !== 0n && width[0] * sum[1] * (4n << DECIDED) < abs(sum[0]) * width[1]) {
      // The exact value is the simplest number of the interval, with few bits.
      const k = 600 - (log2(sum) - 1);
      const m = k >= 0 ? roundDiv(sum[0] << BigInt(k), 2n * sum[1]) : roundDiv(sum[0], 2n * sum[1] << BigInt(-k));
      return nearest(m, -k) + 0;
    }
  }
}

const span = ([v, e]: Approx, w: number): Ends => [
  [v - e, pow2(w)],
  [v + e, pow2(w)],
];

/** The interval from the least to the greatest of some fractions. */
function around(xs: Frac[]): Ends {
  let [lo, hi] = [xs[0]!, xs[0]!];
  for (const x of xs) {
    if (less(x, lo)) lo = x;
    if (less(hi, x)) hi = x;
  }
  return [lo, hi];
}

// Constants and series ----------------------------------------------------------------------------

const pis = new Map<number, bigint>();
const ln2s = new Map<number, bigint>();

function atanInverse(k: bigint, w: number): bigint {
  let power = pow2(w) / k;
  let total = 0n;
  let sign = 1n;
  for (let j = 1n; power !== 0n; j += 2n) {
    total += sign * (power / j);
    power /= k * k;
    sign = -sign;
  }
  return total;
}

/** π in units of 2^-w, off by less than 1. */
function pi(w: number): bigint {
  let v = pis.get(w);
  if (v === undefined) {
    v = (16n * atanInverse(5n, w + 32) - 4n * atanInverse(239n, w + 32)) >> 32n;
    pis.set(w, v);
  }
  return v;
}

/** ln 2 in units of 2^-w, off by less than 1. */
function ln2(w: number): bigint {
  let v = ln2s.get(w);
  if (v === undefined) {
    let power = pow2(w + 32) / 3n;
    let total = 0n;
    for (let j = 1n; power !== 0n; j += 2n) {
      total += power / j;
      power /= 9n;
    }
    v = (2n * total) >> 32n;
    ln2s.set(w, v);
  }
  return v;
}

/** sin and cos of an angle from -1 to 1, with one bound on the error of both. */
function sinCosSmall(t: bigint, e: bigint, w: number): [bigint, bigint, bigint] {
  const W = BigInt(w);
  let sin = 0n;
  let cos = 0n;
  let term = 1n << W;
  let j = 0;
  while (term !== 0n && term !== -1n) {
    const signed = j % 4 < 2 ? term : -term;
    if (j % 2 === 1) sin += signed;
    else cos += signed;
    j++;
    term = floorDiv((term * t) >> W, BigInt(j));
  }
  return [sin, cos, e + BigInt(3 * j + 3)];
}

function turned(k: bigint, [s, c, e]: [bigint, bigint, bigint]): [bigint, bigint, bigint] {
  const q = Number(((k % 4n) + 4n) % 4n);
  return [[s, c, -s, -c][q]!, [c, -s, -c, s][q]!, e];
}

/** sin and cos of an angle in radians. */
function sinCos([v, e]: Approx, w: number): [bigint, bigint, bigint] {
  const p = pi(w + 64);
  // The angle less the nearest multiple of π / 2.
  const k = floorDiv((v << 66n) + p, 2n * p);
  const t = ((v << 65n) - k * p) >> 65n;
  return turned(k, sinCosSmall(t, e + 2n + (abs(k) >> 64n), w));
}

/** sin and cos of an angle, their error, and the bits after the point that they have. */
type Angle = (x: Frac, w: number) => [bigint, bigint, bigint, number];

const radians: Angle = (x, w) => {
  // More bits for a large angle, so that what is left of it after the turns is as close.
  const g = w + Math.max(log2(x), 0) + 8;
  return [...sinCos([fixed(x, g), 1n], g), g];
};

const degrees: Angle = ([n, d], w) => {
  const k = roundDiv(n, 90n * d);
  const t = floorDiv((n - 90n * k * d) * pi(w + 16), 180n * d) >> 16n;
  return [...turned(k, sinCosSmall(t, 2n, w)), w];
};

/** The ends of a / b, for two values with the same error, or for an a with none. */
function divided(a: bigint, ea: bigint, b: bigint, e: bigint): Ends {
  if (abs(b) <= e) return null;
  return around([a - ea, a + ea].flatMap((n) => [over(n, b - e), over(n, b + e)]));
}

/** The angle of [x y], whose length is not below 2^(w - 1). */
function angleOf([vy, ey]: Approx, [vx, ex]: Approx, w: number): Approx {
  const W = BigInt(w);
  let [ay, ax] = [abs(vy), abs(vx)];
  const steep = ay > ax;
  if (steep) [ay, ax] = [ax, ay];
  let z = (ay << W) / ax;
  // The larger of the two is at least 0.35, so the ratio is off by at most this.
  let e = 6n * (ey + ex) + 2n;
  let halvings = 0n;
  while (z >> (W - 4n) !== 0n) {
    // atan z = 2 atan(z / (1 + √(1 + z²)))
    z = (z << W) / ((1n << W) + root((1n << (2n * W)) + z * z));
    e = e / 2n + 2n;
    halvings++;
  }
  const z2 = (z * z) >> W;
  let power = z;
  let total = 0n;
  let j = 1n;
  while (power !== 0n) {
    total += j % 4n === 1n ? power / j : -(power / j);
    power = (power * z2) >> W;
    j += 2n;
  }
  let v = total << halvings;
  e = (e + 2n * j) << halvings;
  const p = pi(w);
  if (steep) [v, e] = [p / 2n - v, e + 2n];
  if (vx < 0n) [v, e] = [p - v, e + 1n];
  return [vy < 0n ? -v : v, e];
}

/** The natural logarithm of an exact number above 0. */
function ln(x: Frac, w: number): Approx {
  const W = BigInt(w);
  let k = log2(x);
  let [n, d] = k >= 0 ? [x[0], x[1] << BigInt(k)] : [x[0] << BigInt(-k), x[1]];
  if (2n * n > 3n * d) [d, k] = [2n * d, k + 1];
  if (4n * n < 3n * d) [n, k] = [2n * n, k - 1];
  const z = floorDiv((n - d) << W, n + d);
  const z2 = (z * z) >> W;
  let power = z;
  let total = 0n;
  let j = 1n;
  while (power !== 0n && power !== -1n) {
    total += floorDiv(power, j);
    power = (power * z2) >> W;
    j += 2n;
  }
  return [2n * total + BigInt(k) * ln2(w), 4n * j + BigInt(Math.abs(k)) + 4n];
}

/** e^x as [v, e, n], for the value v × 2^n with the error e. */
function expOf([v, e]: Approx, w: number): [bigint, bigint, number] {
  const W = BigInt(w);
  const l = ln2(w);
  const n = floorDiv(2n * v + l, 2n * l);
  const r = v - n * l;
  let term = 1n << W;
  let total = 0n;
  let j = 0n;
  while (term !== 0n && term !== -1n) {
    total += term;
    j++;
    term = floorDiv((term * r) >> W, j);
  }
  return [total, 2n * (e + abs(n) + 1n) + 3n * j + 3n, Number(n)];
}

/** The ends of v × 2^n with the error e. */
function scaled(v: bigint, e: bigint, w: number, n: number): [Frac, Frac] {
  const k = n - w;
  const unit = (x: bigint): Frac => (k >= 0 ? [x << BigInt(k), 1n] : [x, pow2(-k)]);
  return [unit(v - e), unit(v + e)];
}

// Pairs of binary64 numbers -------------------------------------------------------------------------

/** hi + lo, with lo below half the last bit of hi. */
type Pair = readonly [number, number];

const SPLIT = 134217729;

function sumOf(a: number, b: number): Pair {
  const s = a + b;
  const v = s - a;
  return [s, a - (s - v) + (b - v)];
}

function productOf(a: number, b: number): Pair {
  const p = a * b;
  const s = SPLIT * a;
  const ah = s - (s - a);
  const al = a - ah;
  const t = SPLIT * b;
  const bh = t - (t - b);
  const bl = b - bh;
  return [p, ah * bh - p + ah * bl + al * bh + al * bl];
}

function addPairs(a: Pair, b: Pair): Pair {
  const [s, e] = sumOf(a[0], b[0]);
  const [t, f] = sumOf(a[1], b[1]);
  const [u, g] = sumOf(s, e + t);
  return sumOf(u, g + f);
}

function multiplyPairs(a: Pair, b: Pair): Pair {
  const [p, e] = productOf(a[0], b[0]);
  return sumOf(p, e + a[0] * b[1] + a[1] * b[0]);
}

const pairOf = (v: bigint, w: number): Pair => {
  const hi = nearest(v, -w);
  const [n, d] = minus([v, pow2(w)], frac(hi));
  return [hi, quotient(n, d)];
};

// 1 / j! as pairs, for the series of sin and cos.
const INVERSES: Pair[] = (() => {
  const out: Pair[] = [];
  let f = 1n;
  for (let j = 0n; j < 28n; j++) {
    if (j > 0n) f *= j;
    out.push(pairOf(pow2(400) / f, 400));
  }
  return out;
})();
const DEGREE: Pair = pairOf(pi(200) / 180n, 200);

// The error of a sine or a cosine computed with pairs, as a part of its size, is far below this.
const PAIR_ERROR = 2 ** -80;

/** The binary64 number nearest to a value near a pair, or null when its error could change it. */
function settled([hi, lo]: Pair): number | null {
  const e = Math.abs(hi) * PAIR_ERROR;
  return hi + (lo - e) === hi && hi + (lo + e) === hi ? hi : null;
}

/** The sine (part 0) or the cosine (part 1) of an angle in degrees from -45 to 45, as a pair. */
function smallDegrees(d: number, part: number): Pair {
  const t = multiplyPairs([d, 0], DEGREE);
  const t2 = multiplyPairs(t, t);
  const last = part === 0 ? 27 : 26;
  let sum: Pair = INVERSES[last]!;
  for (let j = last - 2; j >= 0; j -= 2) {
    const below = multiplyPairs(sum, t2);
    sum = addPairs(INVERSES[j]!, [-below[0], -below[1]]);
  }
  return part === 0 ? multiplyPairs(sum, t) : sum;
}

/** The sine or the cosine of an angle in degrees as a pair, or null for one too small for pairs. */
function pairDegrees(x: number, part: number): Pair | null {
  let r = x % 360;
  const k = Math.round(r / 90);
  r -= 90 * k;
  if (Math.abs(r) < 1e-100) return null;
  const q = (((k + part) % 4) + 4) % 4;
  const v = smallDegrees(r, q % 2);
  return q < 2 ? v : [-v[0], -v[1]];
}

// The functions --------------------------------------------------------------------------------------

type Name = "sin" | "cos" | "one";

function ofAngle(angle: Angle, x: number, top: Name, bottom: Name): number {
  const q = frac(x);
  return rounded((w) => {
    const [s, c, e, g] = angle(q, w);
    const value = { sin: s, cos: c, one: pow2(g) };
    if (bottom === "one") return span([value[top], e], g);
    return divided(value[top], top === "one" ? 0n : e, value[bottom], e);
  });
}

export const sin = (x: number): number => (x === 0 ? 0 : ofAngle(radians, x, "sin", "one"));
export const cos = (x: number): number => (x === 0 ? 1 : ofAngle(radians, x, "cos", "one"));
export const tan = (x: number): number => (x === 0 ? 0 : ofAngle(radians, x, "sin", "cos"));
export const cot = (x: number): number | null => (x === 0 ? null : ofAngle(radians, x, "cos", "sin"));
export const sec = (x: number): number => (x === 0 ? 1 : ofAngle(radians, x, "one", "cos"));
export const csc = (x: number): number | null => (x === 0 ? null : ofAngle(radians, x, "one", "sin"));

// By Niven's theorem, the sine of a rational number of degrees is rational only at the multiples of
// 30, and its tangent only at those of 45.
const HALVES: Record<number, [number | null, number | null]> = { 0: [0, 2], 30: [1, null], 60: [null, 1] };

/** Twice the sine and twice the cosine of x degrees, each when it is a whole number. */
function halves(x: number): [number | null, number | null] {
  const r = ((x % 360) + 360) % 360;
  // A tiny negative angle is not a multiple of 30, though adding 360 to it rounds to one.
  if (r % 30 !== 0 || x % 30 !== 0) return [null, null];
  let [s, c] = HALVES[r % 90]!;
  for (let k = 0; k < Math.floor(r / 90) % 4; k++) [s, c] = [c, s === null ? null : 0 - s];
  return [s, c];
}

function oneOf(x: number, part: number): number {
  const twice = halves(x)[part]!;
  if (twice !== null) return twice / 2;
  const v = pairDegrees(x, part);
  const quick = v && settled(v);
  return quick ?? ofAngle(degrees, x, part === 0 ? "sin" : "cos", "one");
}

export const sind = (x: number): number => oneOf(x, 0);
export const cosd = (x: number): number => oneOf(x, 1);

/** x degrees as a multiple of 45 from 0 to 135, or null for any other angle. */
const eighth = (x: number): number | null => (x % 45 === 0 ? ((((x % 180) + 180) % 180) / 45) % 4 : null);

export function tand(x: number): number | null {
  const k = eighth(x);
  return k === null ? ofAngle(degrees, x, "sin", "cos") : [0, 1, null, -1][k]!;
}

export function cotd(x: number): number | null {
  const k = eighth(x);
  return k === null ? ofAngle(degrees, x, "cos", "sin") : [null, 1, 0, -1][k]!;
}

export function secd(x: number): number | null {
  const c = halves(x)[1];
  return c === null ? ofAngle(degrees, x, "one", "cos") : c === 0 ? null : 2 / c;
}

export function cscd(x: number): number | null {
  const s = halves(x)[0];
  return s === null ? ofAngle(degrees, x, "one", "sin") : s === 0 ? null : 2 / s;
}

/** The point [r × cos a°, r × sin a°]. */
export function polar(r: number, a: number): [number, number] {
  const twice = halves(a);
  const one = (part: number): number => {
    const known = twice[part]!;
    if (known !== null || r === 0) return (r * (known ?? 0)) / 2 + 0;
    const v = pairDegrees(a, part);
    const quick = v && Math.abs(r) > 1e-100 ? settled(multiplyPairs([r, 0], v)) : null;
    if (quick !== null) return quick;
    const q = frac(r);
    return rounded((w) => {
      const [s, c, e, g] = degrees(frac(a), w);
      const [lo, hi] = span([part === 0 ? s : c, e], g)!;
      return around([times(q, lo), times(q, hi)]);
    });
  };
  return [one(1), one(0)];
}

const approx = (x: Frac, w: number): Approx => [fixed(x, w), 1n];
const rootOf = (x: Frac, w: number): Approx => [root(fixed(x, 2 * w)), 2n];

const ONE: Frac = [1n, 1n];
type Side = (w: number) => Approx;

/** Each inverse function is the angle of a point: its y and its x. */
function inverse(name: "asin" | "acos" | "atan" | "acot", x: Frac): [Side, Side] {
  const [n, d] = x;
  const other: Frac = [d * d - n * n, d * d];
  if (name === "asin") return [(w) => approx(x, w), (w) => rootOf(other, w)];
  if (name === "acos") return [(w) => rootOf(other, w), (w) => approx(x, w)];
  // The point of an atan or an acot of a large number is brought to a length near 1.
  const far = max(abs(n), d);
  const [a, b]: [Side, Side] = [(w) => approx([n, far], w), (w) => approx([d, far], w)];
  return name === "atan" ? [a, b] : [b, a];
}

const inRadians = ([y, x]: [Side, Side]): number => rounded((w) => span(angleOf(y(w), x(w), w), w));

function inDegrees([y, x]: [Side, Side]): number {
  const v = rounded((w) => {
    const [t, e] = angleOf(y(w), x(w), w);
    const p = pi(w);
    const found = [t - e, t + e].flatMap((a): Frac[] => [
      [180n * a, p - 1n],
      [180n * a, p + 1n],
    ]);
    return around(t < 0n ? found.map((f) => plus(f, [360n, 1n])) : found);
  });
  // The angle just below 360 rounds to 360, which is 0 in the interval of an angle.
  return v >= 360 ? 0 : v;
}

const under = (x: number): Frac => {
  const [n, d] = frac(x);
  return over(d, n);
};

export const asin = (x: number): number | null => (Math.abs(x) > 1 ? null : x === 0 ? 0 : inRadians(inverse("asin", frac(x))));
export const acos = (x: number): number | null => (Math.abs(x) > 1 ? null : x === 1 ? 0 : inRadians(inverse("acos", frac(x))));
export const atan = (x: number): number => (x === 0 ? 0 : inRadians(inverse("atan", frac(x))));
export const acot = (x: number): number => inRadians(inverse("acot", frac(x)));
export const asec = (x: number): number | null => (Math.abs(x) < 1 ? null : x === 1 ? 0 : inRadians(inverse("acos", under(x))));
export const acsc = (x: number): number | null => (Math.abs(x) < 1 ? null : inRadians(inverse("asin", under(x))));

const ASIND = new Map([[0, 0], [0.5, 30], [-0.5, 330], [1, 90], [-1, 270]]);
const ACOSD = new Map([[1, 0], [0.5, 60], [0, 90], [-0.5, 120], [-1, 180]]);
const ATAND = new Map([[0, 0], [1, 45], [-1, 315]]);
const ACOTD = new Map([[0, 90], [1, 45], [-1, 135]]);

export const asind = (x: number): number | null => (Math.abs(x) > 1 ? null : (ASIND.get(x) ?? inDegrees(inverse("asin", frac(x)))));
export const acosd = (x: number): number | null => (Math.abs(x) > 1 ? null : (ACOSD.get(x) ?? inDegrees(inverse("acos", frac(x)))));
export const atand = (x: number): number => ATAND.get(x) ?? inDegrees(inverse("atan", frac(x)));
export const acotd = (x: number): number => ACOTD.get(x) ?? inDegrees(inverse("acot", frac(x)));
// 1 / x is one of the values of the tables only for these x, whose quotient is exact.
const known = (x: number): number => (Math.abs(x) === 1 || Math.abs(x) === 2 ? 1 / x : Number.NaN);
export const asecd = (x: number): number | null => (Math.abs(x) < 1 ? null : (ACOSD.get(known(x)) ?? inDegrees(inverse("acos", under(x)))));
export const acscd = (x: number): number | null => (Math.abs(x) < 1 ? null : (ASIND.get(known(x)) ?? inDegrees(inverse("asin", under(x)))));

/** The angle of [x y] in degrees, from 0 up to 360, and null at [0 0]. */
export function arg(x: number, y: number): number | null {
  const far = Math.max(Math.abs(x), Math.abs(y));
  if (far === 0) return null;
  if (x === 0 || y === 0 || Math.abs(x) === Math.abs(y)) {
    const turns = { "1 0": 0, "1 1": 45, "0 1": 90, "-1 1": 135, "-1 0": 180, "-1 -1": 225, "0 -1": 270, "1 -1": 315 };
    return turns[`${Math.sign(x) + 0} ${Math.sign(y) + 0}` as keyof typeof turns];
  }
  const [n, d] = frac(far);
  const [a, b] = [frac(x), frac(y)];
  return inDegrees([(w) => approx([b[0] * d, b[1] * n], w), (w) => approx([a[0] * d, a[1] * n], w)]);
}

/** The square root of an exact number from 0 up. */
function squareRoot(x: Frac): number {
  if (x[0] === 0n) return 0;
  const [n, d] = [root(x[0]), root(x[1])];
  if (n * n === x[0] && d * d === x[1]) return toNumber([n, d]);
  // As many bits for a small number as for a large one.
  const more = Math.max(-log2(x), 0);
  return rounded((w) => span(rootOf(x, w + more), w + more));
}

const square = (x: Frac): Frac => times(x, x);

export const hypot = (x: number, y: number): number => squareRoot(plus(square(frac(x)), square(frac(y))));

export function dist(ax: number, ay: number, bx: number, by: number): number {
  return squareRoot(plus(square(minus(frac(bx), frac(ax))), square(minus(frac(by), frac(ay)))));
}

export function toDegrees(x: number): number {
  if (x === 0) return 0;
  const [n, d] = frac(x);
  return rounded((w) => around([-1n, 1n].map((e): Frac => [(180n * n) << BigInt(w), d * (pi(w) + e)])));
}

export function toRadians(x: number): number {
  if (x === 0) return 0;
  const [n, d] = frac(x);
  return rounded((w) => around([-1n, 1n].map((e): Frac => [n * (pi(w) + e), (180n * d) << BigInt(w)])));
}

/** ln x, or the logarithm of x in a base, and null where it is undefined. */
export function log(x: number, base?: number): number | null {
  if (!(x > 0) || (base !== undefined && (!(base > 0) || base === 1))) return null;
  if (x === 1) return 0;
  const q = frac(x);
  if (base === undefined) return rounded((w) => span(ln(q, w), w));
  const b = frac(base);
  return rounded((w) => {
    const [n, en] = ln(q, w);
    const [d, ed] = ln(b, w);
    const e = max(en, ed);
    return divided(n, e, d, e);
  });
}

/** e^x, which is infinite above the largest binary64 number. */
export function exp(x: number): number {
  if (x === 0) return 1;
  if (x > 710) return Infinity;
  if (x < -800) return 0;
  const q = frac(x);
  return rounded((w) => {
    const [v, e, n] = expOf([fixed(q, w), 1n], w);
    return scaled(v, e, w, n);
  });
}

// A power past this many bits is past the number limit, or too close to 0 for a binary64 number.
const FAR = 1200;

function powerOf(x: Frac, n: number): Frac {
  const k = BigInt(Math.abs(n));
  const [a, b] = [x[0] ** k, x[1] ** k];
  return n < 0 ? over(b, a) : [a, b];
}

/** a^b, infinite above the largest binary64 number, and null where it is undefined. */
export const power = (a: number, b: number): number | null => powerOfFractions(frac(a), frac(b));

/** x^y for two fractions, such as two ratios, which no real converts (docs/spec/evaluation.md, rule
 * exact-numbers-to-reals). */
export function powerOfFractions(x: Frac, y: Frac): number | null {
  const [a, b] = [toNumber(x), toNumber(y)];
  if (x[0] === 0n) return y[0] < 0n ? null : y[0] === 0n ? 1 : 0;
  const whole = y[0] % y[1] === 0n;
  if (x[0] < 0n && !whole) return null;
  if (x[0] === x[1] || y[0] === 0n) return 1;
  const negative = x[0] < 0n && (y[0] / y[1]) % 2n !== 0n;
  if (x[0] === -x[1]) return negative ? -1 : 1;
  const bits = Math.log2(Math.abs(a)) * b;
  if (Math.abs(bits) > FAR) return (negative ? -1 : 1) * (bits > 0 ? Infinity : 0) + 0;
  if (whole && Math.abs(b) <= 2000) return toNumber(powerOf(x, b));
  const v = rounded((w) => {
    const g = w + 16;
    const [l, e] = ln(size(x), g);
    const [r, f, n] = expOf([fixed(times(y, [l, 1n]), 0), fixed(times(size(y), [e, 1n]), 0) + 2n], g);
    return scaled(r, f, g, n);
  });
  return negative ? -v : v;
}

/** a^b for complex numbers, by its principal value, as its real and imaginary parts. */
export function complexPower(a: [number, number], b: [number, number]): [number, number] | null {
  if (a[0] === 0 && a[1] === 0) return b[0] > 0 ? [0, 0] : b[0] === 0 && b[1] === 0 ? [1, 0] : null;
  const [ar, ai, br, bi] = [...a, ...b].map(frac) as [Frac, Frac, Frac, Frac];
  if (b[1] === 0 && Number.isInteger(b[0]) && Math.abs(b[0]) <= 200) return wholePower(ar, ai, b[0]);
  const length2 = plus(square(ar), square(ai));
  const far = less(size(ai), size(ar)) ? size(ar) : size(ai);
  const by = (x: Frac): Frac => [x[0] * far[1], x[1] * far[0]];
  const more = Math.max(log2(size(br)), log2(size(bi)), 0);

  /** The logarithm of the length of the result, and its angle. */
  const parts = (w: number): [Approx, Approx, number] => {
    const g = w + 32 + more;
    const [l, el] = ln(length2, g);
    const [t, et] = angleOf(approx(by(ai), g), approx(by(ar), g), g);
    const e = fixed(times(plus(size(br), size(bi)), [el + et, 1n]), 0) + 4n;
    const half: Frac = [l, 2n];
    const whole: Frac = [t, 1n];
    const length = fixed(minus(times(br, half), times(bi, whole)), 0);
    return [[length, e], [fixed(plus(times(bi, half), times(br, whole)), 0), e], g];
  };

  const rough = parts(START);
  const bits = rough[0][0] >> BigInt(rough[2]);
  if (abs(bits) > BigInt(FAR)) {
    if (bits < 0n) return [0, 0];
    const [s, c] = sinCos(rough[1], rough[2]);
    return [c < 0n ? -Infinity : Infinity, s < 0n ? -Infinity : Infinity];
  }
  const one = (part: number): number =>
    rounded((w) => {
      const [length, angle, g] = parts(w);
      const [v, e, n] = expOf(length, g);
      const [s, c, es] = sinCos(angle, g);
      const t = part === 1 ? s : c;
      const ends = scaled(v, e, g, n);
      return around(ends.flatMap((x) => [times(x, [t - es, pow2(g)]), times(x, [t + es, pow2(g)])]));
    });
  // A part that is exactly 0 is never told from 0 by more bits, so it is tested for first.
  const onCircle = equal(length2, ONE);
  let zero = [false, b[0] === 0 && onCircle];
  if ((a[0] === 0 || a[1] === 0 || Math.abs(a[0]) === Math.abs(a[1])) && (b[1] === 0 || onCircle)) {
    // The angle of a in eighths of a turn, times the real part of b.
    const at = arg(a[0], a[1])! / 45;
    const eighths = at > 4 ? at - 8 : at;
    const turn = (((b[0] % 8) * eighths) % 8) + 8;
    zero = [turn % 4 === 2, turn % 4 === 0];
  }
  return [zero[0] ? 0 : one(0), zero[1] ? 0 : one(1)];
}

function wholePower(x: Frac, y: Frac, n: number): [number, number] {
  // Over one denominator, a power of 2, so that the numbers grow by the same bits at each step.
  const d = max(x[1], y[1]);
  const [u, v] = [x[0] * (d / x[1]), y[0] * (d / y[1])];
  let [re, im] = [1n, 0n];
  for (let k = 0; k < Math.abs(n); k++) [re, im] = [re * u - im * v, re * v + im * u];
  const all = d ** BigInt(Math.abs(n));
  if (n >= 0) return [toNumber([re, all]), toNumber([im, all])];
  const length2 = re * re + im * im;
  return [toNumber([re * all, length2]), toNumber([-im * all, length2])];
}

/** One step of the way of a point from the coordinates of one shape to those of another: the frame of a
 * shape, which scales, turns by degrees and then shifts, or, undone, the reverse. */
export interface Step {
  scale: readonly [number, number];
  turn: number;
  shift: readonly [number, number];
  undone: boolean;
}

/** The steps of one step, each of one kind, in the order in which they apply. */
export type Part = { by: "scale" | "over" | "shift" | "turn"; x: number; y: number };

export function partsOf(steps: Step[]): Part[] {
  const out: Part[] = [];
  for (const { scale, turn, shift, undone } of steps) {
    const own: Part[] = [];
    if (scale[0] !== 1 || scale[1] !== 1) own.push({ by: undone ? "over" : "scale", x: scale[0], y: scale[1] });
    if (turn % 360 !== 0) own.push({ by: "turn", x: undone ? -turn : turn, y: 0 });
    if (shift[0] !== 0 || shift[1] !== 0) own.push({ by: "shift", x: undone ? -shift[0] : shift[0], y: undone ? -shift[1] : shift[1] });
    out.push(...(undone ? own.reverse() : own));
  }
  return out;
}

function pairOver(a: Pair, b: number): Pair {
  const q = a[0] / b;
  const back = productOf(q, b);
  const rest = addPairs(a, [-back[0], -back[1]]);
  return sumOf(q, rest[0] / b);
}

/** A point after some parts, each coordinate exact and rounded once (docs/spec/evaluation.md, rules
 * point-reads and number-limit). */
export function moved(parts: Part[], [x, y]: readonly [number, number]): [number, number] {
  return movedByPairs(parts, [x, 0], [y, 0]) ?? movedExactly(parts, [frac(x), frac(y)]);
}

/** As moved does, from a point whose coordinates are exact. */
export function movedFrom(parts: Part[], p: ExactPoint): [number, number] {
  const pair = (x: Frac): Pair => {
    const hi = toNumber(x);
    return [hi, toNumber(minus(x, frac(hi)))];
  };
  // With no turn, two fractions rounded once take less time than two pairs made from them.
  return (turnsRight(parts) ? null : movedByPairs(parts, pair(p[0]), pair(p[1]))) ?? movedExactly(parts, p);
}

function movedByPairs(parts: Part[], px: Pair, py: Pair): [number, number] | null {
  // The largest size on the way, which bounds the error of what is left after a difference.
  let most = 0;
  for (const p of parts) {
    if (p.by === "scale") [px, py] = [multiplyPairs(px, [p.x, 0]), multiplyPairs(py, [p.y, 0])];
    else if (p.by === "over") [px, py] = [pairOver(px, p.x), pairOver(py, p.y)];
    else if (p.by === "shift") {
      most = Math.max(most, Math.abs(p.x), Math.abs(p.y));
      [px, py] = [addPairs(px, [p.x, 0]), addPairs(py, [p.y, 0])];
    } else {
      const [s, c] = [turnPart(p.x, 0), turnPart(p.x, 1)];
      if (!s || !c) return null;
      const [cx, sx, cy, sy] = [multiplyPairs(c, px), multiplyPairs(s, px), multiplyPairs(c, py), multiplyPairs(s, py)];
      [px, py] = [addPairs(cx, [-sy[0], -sy[1]]), addPairs(sx, cy)];
    }
    const size = Math.max(Math.abs(px[0]), Math.abs(py[0]));
    if (p.by === "scale" || p.by === "over") most *= p.by === "scale" ? Math.max(Math.abs(p.x), Math.abs(p.y)) : 1 / Math.min(Math.abs(p.x), Math.abs(p.y));
    most = Math.max(most, size);
    if (!(most < 1e290) || (size !== 0 && size < 1e-200)) return null;
  }
  const e = most * PAIR_ERROR;
  const done = ([hi, lo]: Pair): number | null => (hi + (lo - e) === hi && hi + (lo + e) === hi ? hi + 0 : null);
  const [a, b] = [done(px), done(py)];
  return a === null || b === null ? null : [a, b];
}

/** The sine or the cosine of an angle as a pair, exact at the multiples of 30 that have one. */
function turnPart(deg: number, part: number): Pair | null {
  const twice = halves(deg)[part]!;
  return twice === null ? pairDegrees(deg, part) : [twice / 2, 0];
}

/** A point after some parts, exact, when each turn is by a multiple of 90 degrees. */
export function movedRight(parts: Part[], [a, b]: ExactPoint): ExactPoint {
  for (const p of parts) {
    const [u, v] = [frac(p.x), frac(p.y)];
    if (p.by === "scale") [a, b] = [times(a, u), times(b, v)];
    else if (p.by === "over") [a, b] = [over(a[0] * u[1], a[1] * u[0]), over(b[0] * v[1], b[1] * v[0])];
    else if (p.by === "shift") [a, b] = [plus(a, u), plus(b, v)];
    else for (let k = (((p.x / 90) % 4) + 4) % 4; k > 0; k--) [a, b] = [[-b[0], b[1]], a];
  }
  return [a, b];
}

const turnsRight = (parts: Part[]): boolean => parts.every((p) => p.by !== "turn" || p.x % 90 === 0);

function movedExactly(parts: Part[], from: ExactPoint): [number, number] {
  if (turnsRight(parts)) {
    const [a, b] = movedRight(parts, from);
    return [toNumber(a), toNumber(b)];
  }
  const at = (w: number): [bigint, bigint, bigint] => {
    let [a, b, e]: [bigint, bigint, bigint] = [fixed(from[0], w), fixed(from[1], w), 1n];
    for (const p of parts) {
      const [u, v] = [frac(p.x), frac(p.y)];
      if (p.by === "shift") [a, b, e] = [a + fixed(u, w), b + fixed(v, w), e + 1n];
      else if (p.by === "turn") {
        const [s, c, es] = degrees(u, w);
        const W = BigInt(w);
        const size = max(abs(a), abs(b)) + e;
        [a, b, e] = [(c * a - s * b) >> W, (s * a + c * b) >> W, 2n * e + ((2n * size * es) >> W) + 2n];
      } else {
        const [m, n]: [Frac, Frac] = p.by === "scale" ? [u, v] : [over(u[1], u[0]), over(v[1], v[0])];
        const more = max(fixed([abs(m[0]), m[1]], 0), fixed([abs(n[0]), n[1]], 0)) + 1n;
        [a, b, e] = [floorDiv(a * m[0], m[1]), floorDiv(b * n[0], n[1]), e * more + 1n];
      }
    }
    return [a, b, e];
  };
  const one = (k: 0 | 1): number =>
    rounded((w) => {
      const found = at(w);
      // Closer to 0 than this, it is 0: the coordinates are sums of a few products.
      if (w > 1500 && abs(found[k]) >> BigInt(w - 1200) === 0n) return [[0n, 1n], [0n, 1n]];
      return span([found[k], found[2]], w);
    });
  return [one(0), one(1)];
}

/** The exact value of an expression on fractions, rounded once. */
export const once = (value: Frac): number => toNumber(value);

/** a + t × (b - a), rounded once. */
export function between(a: number, b: number, t: number): number {
  const part = multiplyPairs(sumOf(b, -a), [t, 0]);
  const quick = tiny(part[0]) ? null : settled(addPairs([a, 0], part));
  if (quick !== null) return quick + 0;
  const from = frac(a);
  return once(plus(from, times(frac(t), minus(frac(b), from))));
}

/** a + k × b, rounded once. */
export function stepped(a: number, k: number, b: number): number {
  const part = productOf(k, b);
  const quick = tiny(part[0]) ? null : settled(addPairs([a, 0], part));
  return quick === null ? once(plus(frac(a), times(frac(k), frac(b)))) : quick + 0;
}

/** Whether the parts of a pair may be too small to be exact. */
const tiny = (x: number): boolean => x !== 0 && Math.abs(x) < 1e-250;
export { less as lessFraction, minus as subtractFractions, plus as addFractions, times as multiplyFractions };
export type { Frac };
