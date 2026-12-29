// The lifecycle of each canvas (docs/spec/lifecycle.md). State -1 is the state when the page opens. The
// on-view of a canvas is triggered once, when the first of its copies comes into view, if what it moves
// still has its values of state -1. A canvas is ready from the moment when its on-view ends or is
// cancelled, or when the page opens for one with no on-view, and stays ready. Its on-ready is
// triggered once, then.
import { VIEW, type Scheduler } from "./animate.ts";
import type { Obj } from "./doc.ts";
import type { Player } from "./player.ts";
import type { Runtime } from "./runtime.ts";
import { same } from "./same.ts";

interface Canvas {
  views: number[];
  readies: number[];
  // The writer of its on-view, once it is triggered.
  writer: object | null;
  // The values its on-views move, as they were at page load.
  atLoad: Map<string, unknown>;
  // Whether a copy of it has come into view, and whether its on-readies have been triggered.
  seen: boolean;
  readied: boolean;
}

export class Lifecycle {
  private canvases = new Map<number, Canvas>();

  constructor(
    private rt: Runtime,
    private scheduler: Scheduler,
    private player: (o: Obj) => Player,
    private active: (i: number) => boolean,
    // Called when a canvas becomes ready, so every element shows it.
    private changed: () => void,
  ) {
    const keys = (i: number) =>
      player(rt.objects[i]!).targets.flatMap((t) => {
        const at = t.indexOf(":");
        return rt.slotsOf(Number(t.slice(0, at)), t.slice(at + 1) || null);
      });
    rt.objects.forEach((o, c) => {
      if (o.kind !== "canvas") return;
      const views = listeners(rt, "on-view", c);
      const atLoad = new Map(views.flatMap(keys).map((k) => [k, rt.freeValue(k)]));
      this.canvases.set(c, { views, readies: listeners(rt, "on-ready", c), writer: null, atLoad, seen: false, readied: false });
      if (views.length > 0) rt.unready.add(c);
    });
  }

  /** Whether the view is ready. A display and a readout always are. */
  ready(view: number): boolean {
    return !this.rt.unready.has(view);
  }

  /** A copy of the view came into view for the first time: when it is the first copy to do so, the
   * on-view is triggered, if what it moves still matches state -1 (rule on-view-trigger). */
  seen(view: number): void {
    const c = this.canvases.get(view);
    if (!c) return;
    const first = !c.seen;
    c.seen = true;
    const fresh = [...c.atLoad].every(([k, v]) => same(this.rt.freeValue(k), v));
    if (first && fresh && !this.ready(view)) for (const i of c.views) this.play(i, (writer) => (c.writer = writer));
    this.check(view);
  }

  /** Makes the view ready when it is time (rule canvas-ready), and triggers its on-ready the first
   * time that a copy of it is drawn while it is ready (rule on-ready-trigger). */
  check(view: number): void {
    const c = this.canvases.get(view);
    if (!c) return;
    if (!this.ready(view)) {
      if (!c.seen || (c.writer !== null && this.scheduler.runs(c.writer))) return;
      this.rt.unready.delete(view);
    }
    if (c.readied) return;
    c.readied = true;
    for (const i of c.readies) this.play(i);
    this.changed();
  }

  // begins is told of the writer before it writes anything, since a write may ask whether it runs.
  private play(i: number, begins: (writer: object) => void = () => {}): void {
    if (!this.active(i)) return;
    const o = this.rt.objects[i]!;
    const writer = {};
    begins(writer);
    const priority = o.priority ?? (o.kind === "on-view" ? VIEW : undefined);
    this.scheduler.start(this.player(o), writer, { reader: false, priority });
  }
}

function listeners(rt: Runtime, kind: string, view: number): number[] {
  const out: number[] = [];
  rt.objects.forEach((o, i) => {
    if (o.kind === kind && o.parent === view) out.push(i);
  });
  return out;
}
