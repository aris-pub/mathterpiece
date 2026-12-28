// Colors as the runtime holds them: CSS text in one form for each color, so that two colors are
// equal exactly when their texts are. A channel is a real from 0 to 1 that is never rounded
// (docs/spec/evaluation.md, rule color-channel-values): a color whose channels are all k / 255 is
// #rrggbbaa, every other one is color(srgb r g b / a), and a color with a dark value of its own is
// light-dark(L, D) of two of these.
import * as exact from "./exact.ts";

const LIGHT_DARK = "light-dark(";

/** A color's value on a light page; one with no dark value of its own is the same in both. */
export function light(color: string): string {
  return color.startsWith(LIGHT_DARK) ? color.slice(LIGHT_DARK.length, color.indexOf(",")) : color;
}

/** A color's value on a dark page. */
export function dark(color: string): string {
  return color.startsWith(LIGHT_DARK) ? color.slice(color.indexOf(",") + 2, -1) : color;
}

/** a on a light page and b on a dark one, which the browser picks by the color scheme. */
export function lightDark(a: string, b: string): string {
  const [l, d] = [light(a), dark(b)];
  return l === d ? l : `${LIGHT_DARK}${l}, ${d})`;
}

/** The channels r, g, b and a of a color with one value. */
export function channels(color: string): number[] {
  if (color.startsWith("#")) return [1, 3, 5, 7].map((k) => Number.parseInt(color.slice(k, k + 2), 16) / 255);
  return color.slice("color(srgb ".length, -1).replace(" /", "").split(" ").map(Number);
}

/** The color with the channels r, g, b and a, each brought into the range from 0 to 1. */
export function colorFrom(written: number[]): string {
  const cs = written.map((c) => Math.min(Math.max(c, 0), 1) + 0);
  const bytes = cs.map((c) => Math.round(c * 255));
  if (cs.every((c, i) => bytes[i]! / 255 === c)) return `#${bytes.map((b) => b.toString(16).padStart(2, "0")).join("")}`;
  const [r, g, b, a] = cs;
  return `color(srgb ${r} ${g} ${b} / ${a})`;
}

/** A color as the .mtpc writes it: its four channels, or those of its light and its dark value. */
export function readColor(written: number[]): string {
  if (written.length === 4) return colorFrom(written);
  return lightDark(colorFrom(written.slice(0, 4)), colorFrom(written.slice(4)));
}

/** t of the way from a to b, as CSS color-mix in sRGB computes it: with premultiplied alpha. Each
 * mode is mixed on its own. */
export function mix(a: string, b: string, t: number): string {
  if (a.startsWith(LIGHT_DARK) || b.startsWith(LIGHT_DARK)) {
    return lightDark(mixOne(light(a), light(b), t), mixOne(dark(a), dark(b), t));
  }
  return mixOne(a, b, t);
}

/** Each channel is worked out exactly and rounded once, as the compiler folds it
 * (docs/spec/evaluation.md, rule correctly-rounded-reals). */
function mixOne(a: string, b: string, t: number): string {
  if (a === b) return a;
  const ratio = (x: number): exact.Exact => {
    const [m, e] = exact.exactOf(x);
    return e >= 0 ? exact.make(m << BigInt(e), 1n) : exact.make(m, 1n << BigInt(-e));
  };
  const [ca, cb] = [channels(a).map(ratio), channels(b).map(ratio)];
  const [wa, wb] = [exact.multiply([ca[3]!, exact.subtract([1, ratio(t)])]), exact.multiply([cb[3]!, ratio(t)])];
  const alpha = exact.add([wa, wb]);
  if (exact.compare(alpha, 0) === 0) return "#00000000";
  const mixed = [0, 1, 2].map((k) => exact.divide(exact.add([exact.multiply([ca[k]!, wa]), exact.multiply([cb[k]!, wb])]), alpha));
  return colorFrom([...mixed, alpha].map((x) => exact.toReal(x) as number));
}
