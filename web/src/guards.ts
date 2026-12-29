// The guards of a writer (docs/spec/reactivity.md, rule guard-limits), on the value that the writer
// or one of its movements writes to a container.
import type { Guard } from "./doc.ts";
import type { Runtime } from "./runtime.ts";

// The two containers that a target made of two of them stands for (docs/spec/concurrency.md, rule
// target-containers), in the order of the coordinates of the point that is written to it.
const PARTS: Record<string, [string, string]> = { pos: ["x", "y"], shift: ["shift-x", "shift-y"] };

/** The value as the guards allow it to be written to the container. */
export function guarded(rt: Runtime, guards: Guard[], id: number, attr: string | null, v: unknown, names: Record<string, unknown> = {}): unknown {
  if (guards.length === 0) return v;
  const on = (key: string | null) => guards.filter((g) => g.container[0] === id && g.container[1] === key);
  if (typeof v === "number") return on(attr).reduce((x, g) => rt.clamp(g, x, names), v);
  if (!Array.isArray(v) || v.length !== 2 || !v.every((x) => typeof x === "number")) return v;
  // Each coordinate of a point is limited on its own: c.x of a write to c.pos, and p.x of one to p.
  const parts = PARTS[attr ?? ""];
  return v.map((x, i) => [...(parts ? on(parts[i]!) : []), ...on(`${attr ?? ""}[${i}]`)].reduce((n, g) => rt.clamp(g, n, names), x as number));
}
