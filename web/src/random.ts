// Random values, computed from a seed (mtp-bjn0): the same seed, place and position always give
// the same number, so a page shows the same draws on every refresh, and writing a new seed draws
// them all again.

import { type Frac, addFractions, frac, multiplyFractions, once, subtractFractions } from "./correct.ts";

/** A 32-bit hash of whole numbers, each mixed in turn (docs/spec/evaluation.md, rule random-hash). */
function hash(xs: readonly (number | bigint)[]): number {
  let h = 0x811c9dc5;
  for (const x of xs) {
    h = Math.imul(h ^ (typeof x === "bigint" ? Number(BigInt.asUintN(32, x)) : x >>> 0), 0x01000193);
    h ^= h >>> 15;
    h = Math.imul(h, 0x2c1b3c6d);
    h ^= h >>> 12;
    h = Math.imul(h, 0x297a2d39);
    h ^= h >>> 15;
  }
  return h >>> 0;
}

/** The number that stands for the site of a call in a function, from the site and the whole numbers of
 * the parameters (docs/spec/evaluation.md, rule random-in-function). */
export function siteFor(site: number, parameters: readonly number[]): number {
  return hash([site, ...parameters]);
}

const bits = new DataView(new ArrayBuffer(8));

/** Adds the first and the last 32 bits of a real. 0 + turns -0 into 0, which is the same number. */
export function addBits(x: number, out: number[]): void {
  bits.setFloat64(0, 0 + x);
  out.push(bits.getUint32(0), bits.getUint32(4));
}

/** ⌊u × n⌋, for the number u from 0 up to 1 of a seed, a site and k, worked out exactly. */
export function part(n: number | bigint, seed: number | bigint, site: number, k = 0): bigint {
  return (BigInt(hash([seed, site, k])) * BigInt(n)) >> 32n;
}

/** lo + u × (hi - lo), exact and rounded once. */
export function within(lo: number, hi: number, seed: number | bigint, site: number): number {
  const from = frac(lo);
  const u: Frac = [BigInt(hash([seed, site, 0])), 1n << 32n];
  return once(addFractions(from, multiplyFractions(u, subtractFractions(frac(hi), from))));
}

/** The seed a roll of the dice writes after this one. */
export function nextSeed(seed: number | bigint): number {
  return hash([seed, 0x9e3779b9]);
}

/** The items of xs in an order the seed and the place pick: Fisher and Yates's shuffle. */
export function shuffle<T>(xs: T[], seed: number | bigint, site: number): T[] {
  const out = [...xs];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Number(part(i + 1, seed, site, i));
    [out[i], out[j]] = [out[j]!, out[i]!];
  }
  return out;
}
