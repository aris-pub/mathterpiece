// The pointer over a canvas (docs/spec/reactivity.md, rule listener-triggers). As in JS, the pointer
// is over every shape up the scene tree from the one under it, so a group is entered from any of its
// members and left only when the pointer is off all of them. An on-pointermove executes its movement,
// an instant, at each motion of the pointer over its source, or over the canvas when it has none.
import { bubble, heardIn, holds, pointerNames } from "./click.ts";
import type { Obj } from "./doc.ts";
import { instant, named } from "./drag.ts";
import type { Runtime } from "./runtime.ts";

type Point = [number, number];

export class Pointer {
  private enters = new Map<number, Obj[]>();
  private leaves = new Map<number, Obj[]>();
  private moves: Obj[] = [];
  // The shapes the pointer is over, from the one under it up the scene tree.
  private over: number[] = [];

  constructor(
    private rt: Runtime,
    private canvas: number,
  ) {
    for (const o of rt.objects) {
      if (o.parent !== canvas) continue;
      const into = o.kind === "on-enter" ? this.enters : o.kind === "on-leave" ? this.leaves : null;
      if (into) into.set(o.source!, [...(into.get(o.source!) ?? []), o]);
      if (o.kind === "on-pointermove") this.moves.push(o);
    }
  }

  /** Whether the canvas has an on-pointermove. */
  get hearsMoves(): boolean {
    return this.moves.length > 0;
  }

  /** Whether an on-pointermove listens to the canvas itself. */
  get onCanvas(): boolean {
    return this.moves.some((l) => l.source === null);
  }

  /** Whether an active on-enter, on-leave or on-pointermove hears the pointer on the shape, its
   * own or a container's. */
  hears(shape: number): boolean {
    for (let i: number | null = shape; i !== null; i = this.rt.parent(i)) {
      if (this.active(this.enters, i).length || this.active(this.leaves, i).length) return true;
      if (this.moves.some((l) => l.source === i && this.awake(l))) return true;
    }
    return false;
  }

  /** The pointer is now over the shape hit, or over no shape when hit is null: gives the on-leave
   * and on-enter listeners that sets off, leaves first, innermost first, then enters, outermost
   * first (rule listener-order). */
  onto(hit: number | null): Obj[] {
    const now: number[] = [];
    for (let i = hit; i !== null; i = this.rt.parent(i)) now.push(i);
    const left = this.over.filter((i) => !now.includes(i));
    const entered = now.filter((i) => !this.over.includes(i)).reverse();
    this.over = now;
    return [...left.flatMap((i) => this.active(this.leaves, i)), ...entered.flatMap((i) => this.active(this.enters, i))];
  }

  /** Executes each on-pointermove that a motion of the pointer to a point of the scene reaches: those
   * up the scene tree from the shape under the pointer, and then those of the canvas, until one stops
   * the event. pixel is how many units of the scene one pixel is. act makes the writes of each, as
   * the rules of the Concurrency page decide them. */
  move(scene: Point, pixel: number, act: (listener: Obj, write: () => void) => void): void {
    const rt = this.rt;
    const onShapes = bubble(rt, this.over[0] ?? null, (i) => this.moves.filter((l) => l.source === i && heardIn(l, this.canvas, rt)));
    const stopped = onShapes.some((l) => holds(rt, l, "stop-propagation"));
    const onCanvas = stopped ? [] : this.moves.filter((l) => l.source === null && this.awake(l));
    rt.together(() => {
      for (const l of [...onShapes, ...onCanvas]) {
        act(l, () => instant(rt, l, l.source === null ? named(l, scene) : pointerNames(rt, l, scene, pixel)));
      }
    });
  }

  private active(listeners: Map<number, Obj[]>, shape: number): Obj[] {
    return (listeners.get(shape) ?? []).filter((l) => this.awake(l));
  }

  private awake(l: Obj): boolean {
    return heardIn(l, this.canvas, this.rt) && holds(this.rt, l, "active");
  }
}
