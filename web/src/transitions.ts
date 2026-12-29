// How a value moves from the start of a movement to its end along the default path, the built-in
// function lerp (docs/spec/builtins.md, rule number-functions).
import { mix } from "./colors.ts";

/** What kind of value is moved. A jump holds a value that has none between it and another. */
export type Moves = "number" | "point" | "color" | "list" | "jump";

/** Whether a movement jumps to its end whatever its path is: it starts or ends at none, or runs
 * between two lists of different lengths (docs/spec/time.md, rule list-ends). */
export function jumps(from: unknown, to: unknown): boolean {
  return from === null || to === null || (Array.isArray(from) && Array.isArray(to) && from.length !== to.length);
}

/** The value u of the way from a to b. */
export function along(from: unknown, to: unknown, u: number, moves: Moves): unknown {
  // Exactly the end at 1, whatever rounding would give.
  if (u === 1 || moves === "jump") return to;
  if (moves === "list") {
    const ends = to as unknown[];
    return (from as unknown[]).map((x, i) => (x === null || ends[i] === null ? null : along(x, ends[i], u, itemMoves(x, ends[i]))));
  }
  // A number or a point goes past its ends when the ease does, as a spring overshoots, and a color
  // stops at them.
  if (moves === "color") return mix((from as string | null) ?? "#00000000", (to as string | null) ?? "#00000000", Math.min(Math.max(u, 0), 1));
  if (moves === "point") return (from as number[]).map((x, i) => x + ((to as number[])[i]! - x) * u);
  return (from as number) + ((to as number) - (from as number)) * u;
}

// How an item of a moved list moves.
function itemMoves(from: unknown, to: unknown): Moves {
  if (typeof from === "string" || typeof to === "string") return "color";
  return Array.isArray(from) ? "point" : "number";
}
