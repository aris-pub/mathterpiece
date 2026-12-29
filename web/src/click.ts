// Listeners on a shape or a term (docs/spec/reactivity.md, rule event-propagation): on-click,
// on-release, on-dragstart and on-dragend. As in the DOM, an event on a shape goes up the scene tree
// and triggers every active listener of its kind, on the shape and on each container, until one with
// (stop-propagation true) stops it.
import { apply, compose, invert } from "./builtins.ts";
import type { Obj } from "./doc.ts";
import { named } from "./drag.ts";
import { GROUPS, type Runtime } from "./runtime.ts";

export class Listeners {
  private bySource = new Map<number, Obj[]>();

  constructor(
    private rt: Runtime,
    kind: string,
  ) {
    for (const o of rt.objects) {
      if (o.kind !== kind) continue;
      this.bySource.set(o.source!, [...(this.bySource.get(o.source!) ?? []), o]);
    }
  }

  /** The listeners an event on shape hit, in the view given, sets off, from the shape up. */
  find(hit: number, view?: number): Obj[] {
    return bubble(this.rt, hit, (i) => (this.bySource.get(i) ?? []).filter((l) => heardIn(l, view, this.rt)));
  }
}

/** The name that the movement of a listener on a shape reads, with the pointer at a point of the
 * scene: that point as the listener writes the position of the shape, or for a group, in the coordinates
 * of its shift (rule pointer-binding). pixel is how many units of the scene one pixel is on the canvas,
 * for a shape in a fixed-size group. */
export function pointerNames(rt: Runtime, listener: Obj, scene: [number, number], pixel: number): Record<string, unknown> {
  if (!listener.as) return {};
  const shape = listener.source!;
  const around = rt.toScene(rt.parent(shape), pixel);
  const group = GROUPS.has(rt.objects[shape]!.kind);
  if (!group && !rt.inPixels(shape)) return named(listener, scene);
  return named(listener, apply(invert(group ? around : compose(rt.local(shape), around)), scene) as [number, number]);
}

/** Whether a listener hears an event in a view: only in the one whose body holds it, and only once
 * that view is ready (docs/spec/lifecycle.md, rule before-ready). Whether a copy of the view is quiet
 * is up to that copy. No view given means any. */
export function heardIn(listener: Obj, view?: number, rt?: Runtime): boolean {
  return view === undefined || (listener.parent === view && !rt?.unready.has(view));
}

/** The listeners of an event on hit, up the scene tree from it, each shape's own given by
 * on: the active ones, stopping after a shape where one of them stops the event. */
export function bubble(rt: Runtime, hit: number | null, on: (shape: number) => Obj[]): Obj[] {
  const found: Obj[] = [];
  for (let i = hit; i !== null; i = rt.parent(i)) {
    const here = on(i).filter((l) => holds(rt, l, "active"));
    found.push(...here);
    if (here.some((l) => holds(rt, l, "stop-propagation"))) break;
  }
  return found;
}

/** Whether a bool attribute of a writer is true now. */
export function holds(rt: Runtime, writer: Obj, attr: string): boolean {
  const p = writer.attrs[attr];
  return p !== undefined && rt.value(rt.idOf(writer), attr) === true;
}
