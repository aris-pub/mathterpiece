// Dragging (docs/spec/reactivity.md, rule dragged-shape): a press drags the first shape, from the one
// hit out, that is the source of an active on-drag. At each motion of the pointer the movement of the
// on-drag, an instant, is executed whole, with the name of its (as N) bound to where the pointer has
// moved the position of the shape, or its shift for a group and for a movement of the shift
// (docs/spec/core.md, rule drag-group-shift).
import { LIMIT, apply, compose, invert } from "./builtins.ts";
import { heardIn, holds } from "./click.ts";
import type { Obj } from "./doc.ts";
import { Player } from "./player.ts";
import { GROUPS, type Runtime } from "./runtime.ts";

type Point = [number, number];

interface Held {
  listener: Obj;
  shape: number;
  // Where the pointer and the position or the shift of the shape were at the press.
  grab: Point;
  start: Point;
  shifts: boolean;
  // Whether the pointer has moved since the press.
  moved: boolean;
  // Cancelled by another writer while held: it writes nothing more until the release.
  cancelled: boolean;
}

/** A listener's names: the one of its (as N), bound to a point within the number limit. */
export const named = (l: Obj, at: Point): Record<string, unknown> =>
  l.as ? { [l.as]: at.map((x) => Math.min(Math.max(x, -LIMIT), LIMIT)) } : {};

/** Whether the pointer has no point where a listener needs one: a frame with a scale of 0 around its
 * shape cannot be undone. The listener then does nothing. */
export const pointless = (names: Record<string, unknown>): boolean => Object.values(names).some((p) => (p as Point).some(Number.isNaN));

export class Drags {
  private byShape = new Map<number, Obj[]>();
  private held: Held | null = null;

  constructor(private rt: Runtime) {
    for (const o of rt.objects) {
      if (o.kind === "on-drag") this.byShape.set(o.source!, [...(this.byShape.get(o.source!) ?? []), o]);
    }
  }

  get dragging(): boolean {
    return this.held !== null;
  }

  /** The shape the held drag listens on, and whether the pointer has moved it since the press. */
  get shape(): number | null {
    return this.held?.shape ?? null;
  }

  get moved(): boolean {
    return this.held?.moved ?? false;
  }

  /** The on-drag listener the held drag follows. */
  get listener(): Obj | null {
    return this.held?.listener ?? null;
  }

  /** Another writer cancelled the held drag. */
  cancel(): void {
    if (this.held) this.held.cancelled = true;
  }

  /** Whether a press on shape hit, in the view given, drags anything. */
  draggable(hit: number, view?: number): boolean {
    return this.find(hit, view) !== null;
  }

  private find(hit: number, view?: number): { listener: Obj; shape: number } | null {
    for (let i: number | null = hit; i !== null; i = this.rt.parent(i)) {
      const listener = (this.byShape.get(i) ?? []).find((l) => heardIn(l, view, this.rt) && holds(this.rt, l, "active"));
      if (listener) return { listener, shape: i };
    }
    return null;
  }

  /** Starts dragging whatever a press on shape hit, at a point in scene coordinates, in the view
   * given, grabs. */
  grab(hit: number, scene: Point, view?: number): boolean {
    const found = this.find(hit, view);
    if (!found) return false;
    const { listener, shape } = found;
    const own = ["shift", "shift-x", "shift-y"].map((a) => `${shape}:${a}`);
    const targets = new Player(this.rt, listener.movement!).targets;
    const shifts = GROUPS.has(this.rt.objects[shape]!.kind) || targets.some((t) => own.includes(t));
    const start = (shifts ? this.rt.value(shape, "shift") : this.rt.outside(shape, "pos")) as Point;
    this.held = { listener, shape, grab: this.at(shape, shifts, scene), start, shifts, moved: false, cancelled: false };
    return true;
  }

  /** Moves the held shape with the pointer. */
  move(scene: Point): void {
    const held = this.held;
    if (!held) return;
    held.moved = true;
    if (held.cancelled) return;
    const [px, py] = this.at(held.shape, held.shifts, scene);
    const pointer: Point = [held.start[0] + px - held.grab[0], held.start[1] + py - held.grab[1]];
    instant(this.rt, held.listener, named(held.listener, pointer));
  }

  release(): void {
    this.held = null;
  }

  // A point of the scene in the coordinates in which the drag writes the position of a shape, or its
  // shift.
  private at(shape: number, shifts: boolean, scene: Point): Point {
    const around = this.rt.toScene(this.rt.parent(shape));
    if (shifts) return apply(invert(around), scene) as Point;
    return this.rt.inPixels(shape) ? (apply(invert(compose(this.rt.local(shape), around)), scene) as Point) : scene;
  }
}

/** Executes the movement of an on-drag or an on-pointermove, an instant: every move of it takes no
 * time, and each member of an in-order reads what the ones before it wrote. */
export function instant(rt: Runtime, l: Obj, names: Record<string, unknown>): void {
  if (pointless(names)) return;
  new Player(rt, l.movement!, l.guards ?? [], 0, null, names).seek(0);
}
