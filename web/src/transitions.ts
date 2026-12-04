// How a variable or an attribute moves along a transition: the ease turns progress into how far along the move is,
// and the path (a straight line by default) gives the value there (docs/reference.md,
// "Transitions and animations").
import { mix } from "./builtins.ts";
import type { Attribute } from "./doc.ts";
import type { FnValue } from "./runtime.ts";

/** An ease as a move carries it (docs/mtpc.md, "Steps"). */
/** A function as an ease or a path holds it: an entry of functions, or a container. */
export type HeldFn = { func: number } | Attribute;

export type Ease = string | ["step", number] | ["step-ease", number] | HeldFn;

// The straight line a move with no ease takes; every other ease is a step or a function, the
// usual ones in the standard library's ease file.
export const EASES: Record<string, (t: number) => number> = {
  linear: (t) => t,
};

/** How far along a move is at progress p in [0, 1]. */
export function applyEase(ease: Ease, p: number, fn: (held: HeldFn) => FnValue): number {
  if (typeof ease === "string") return EASES[ease]!(p);
  if (Array.isArray(ease)) {
    const [kind, n] = ease;
    // Each jump of (step n) comes at the start of its interval.
    if (kind === "step") return p >= 1 ? 1 : Math.min(Math.floor(p * n) + 1, n) / n;
    return p >= n ? 1 : 0;
  }
  return Number(fn(ease)([p], null));
}

/** What kind of value is moved, for how it moves when no path is given. */
export type Moves = "number" | "point" | "color" | "list" | "jump";

/** Whether a move runs between two lists of different lengths (docs/spec/time.md, list-ends). */
export function listEnds(from: unknown, to: unknown): boolean {
  return Array.isArray(from) && Array.isArray(to) && from.length !== to.length;
}

/**
 * How a move between two lists of different lengths goes (docs/spec/time.md, list-ends): it jumps
 * as a bool does, at the start unless its ease is a step-ease, which gives the time. Gives the kind
 * and how far along it is. A move with a duration from or to none is a compile error
 * (docs/spec/time.md, none-ends), but a file that breaks that rule must not stop the page, so such
 * a move jumps in the same way.
 */
export function noneEnds(from: unknown, to: unknown, ease: Ease, u: number, moves: Moves): [Moves, number] {
  const jumps = from === null || to === null || (moves === "list" && listEnds(from, to));
  if (moves === "jump" || !jumps) return [moves, u];
  const stepped = Array.isArray(ease) && ease[0] === "step-ease";
  return ["jump", stepped ? u : 1];
}

/** The value u of the way from a to b along a straight line. */
export function along(from: unknown, to: unknown, u: number, moves: Moves): unknown {
  if (moves === "list") {
    const ends = to as unknown[];
    // A move with a duration between lists with an item that is none is a compile error
    // (docs/spec/time.md, none-ends). For a file that breaks that rule, the item stays none, as
    // lerp gives (docs/spec/evaluation.md, none-propagates), so that the page does not stop.
    return (from as unknown[]).map((x, i) => (x === null || ends[i] === null ? null : along(x, ends[i], u, itemMoves(x, ends[i]))));
  }
  // Exactly the end at 1, whatever rounding would give. A number or a point goes past its ends
  // when the ease does, as a spring overshoots; a color or a jump stops at them.
  if (u === 1) return to;
  if (moves === "jump") return u >= 1 ? to : from;
  if (moves === "color") {
    if (u >= 1) return to;
    return mix((from as string | null) ?? "#00000000", (to as string | null) ?? "#00000000", Math.max(u, 0));
  }
  if (moves === "point") return (from as number[]).map((x, i) => x + ((to as number[])[i]! - x) * u);
  return (from as number) + ((to as number) - (from as number)) * u;
}

// How an item of a moved list moves.
function itemMoves(from: unknown, to: unknown): Moves {
  if (typeof from === "string" || typeof to === "string") return "color";
  return Array.isArray(from) ? "point" : "number";
}
