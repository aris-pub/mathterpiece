// Listeners on a shape that play an animation (docs/reference.md, "Controls"): on-click,
// on-release, on-dragstart and on-dragend. As in the DOM, an event on a shape goes up the scene tree and plays
// every listener of its kind whose (active bool) holds, on the shape and on each container,
// until a listener with (stop-propagation true) stops it at its shape.
import { apply, compose, invert } from "./builtins.ts";
import type { Obj } from "./doc.ts";
import type { Runtime } from "./runtime.ts";

export class Listeners {
  private byShape = new Map<number, Obj[]>();

  constructor(
    private rt: Runtime,
    kind: string,
  ) {
    for (const o of rt.objects) {
      if (o.kind !== kind) continue;
      this.byShape.set(o.shape!, [...(this.byShape.get(o.shape!) ?? []), o]);
    }
  }

  /** The listeners an event on shape hit, in the view given, sets off, from the shape up. */
  find(hit: number, view?: number): Obj[] {
    return bubble(this.rt, hit, (i) => (this.byShape.get(i) ?? []).filter((l) => heardIn(l, view, this.rt)));
  }
}

/** The names that the movement of a listener on a shape reads, with the pointer at a point of the
 * scene: pointer is that point measured as the position of the shape is, or for a group as the
 * positions of its members are (Rule pointer-binding). pixel is how many units of the scene one
 * pixel is on the canvas, for a shape in a fixed-size group. */
export function pointerNames(rt: Runtime, listener: Obj, scene: [number, number], pixel: number): Record<string, unknown> {
  const shape = listener.shape!;
  const own = rt.local(shape, rt.objects[shape]!.kind === "group", pixel);
  return { pointer: apply(invert(compose(own, rt.toScene(rt.parent(shape), pixel))), scene) };
}

/** Whether a listener on a shape or a term hears the pointer in a view: only in the one view in its
 * in, the view in whose body it is written (mtp-6k7f), and only while that view is not quiet
 * (mtp-16z) and is ready. No view given means any. */
export function heardIn(listener: Obj, view?: number, rt?: Runtime): boolean {
  if (view === undefined) return true;
  return listener.in?.length === 1 && listener.in[0] === view && !rt?.quiet.has(view) && !rt?.unready.has(view);
}

/** The listeners of an event on hit, up the scene tree from it, each shape's own given by
 * on: the active ones, stopping after a shape where one of them stops the event. */
export function bubble(rt: Runtime, hit: number | null, on: (shape: number) => Obj[]): Obj[] {
  const found: Obj[] = [];
  for (let i = hit; i !== null; i = rt.parent(i)) {
    const here = on(i).filter((l) => holds(rt, l.active));
    found.push(...here);
    if (here.some((l) => holds(rt, l["stop-propagation"], false))) break;
  }
  return found;
}

/** Whether an optional bool attribute holds, absent giving otherwise. */
export function holds(rt: Runtime, attribute: unknown, otherwise = true): boolean {
  return attribute === null || attribute === undefined ? otherwise : Boolean(rt.evaluate(attribute as never));
}
