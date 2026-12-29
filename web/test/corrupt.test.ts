// The runtime's checks of a .mtpc that matches the schema but breaks the spec (src/corrupt.ts,
// docs/spec/compiler-runtime.md, rule corrupt-mtpc). Every file that the compiler writes passes
// them, and a file changed in one place to break a rule fails them.
import { type File, idIn } from "./file-runtime.ts";
import { beforeAll, describe, expect, it } from "vitest";
import { corruptProblem } from "../src/corrupt.ts";
import { schemaProblem } from "../src/schema.ts";
import { compile } from "./conformance/compile.ts";

const raw = import.meta.glob("./data/**/*.mtpc", { query: "?raw", import: "default", eager: true });

describe("the runtime's checks of a corrupt .mtpc", () => {
  it("find no problem in any .mtpc that the compiler writes", () => {
    const files = Object.entries(raw);
    if (files.length === 0) throw new Error("the examples are not compiled; run just web-examples");
    for (const [name, text] of files) expect(corruptProblem(JSON.parse(text as string)), name).toBe(null);
  });
});

describe("a value of an interface that is no object", () => {
  const point = () => compile("(var p positioned [0 7]) (real y p.y)");
  const written = (value: unknown) => {
    const doc = point();
    (doc.objects[0] as unknown as { value: { free: unknown } }).value.free = value;
    return corruptProblem(doc);
  };
  it("is written with the index of its own type", () => {
    const doc = point();
    const at = doc.types.indexOf("point");
    expect((doc.objects[0] as unknown as { value: { free: unknown } }).value.free).toEqual([at, [0, 7]]);
    expect(corruptProblem(doc)).toBe(null);
  });
  it("is refused with no type, with a type that it is no value of, and with an object type", () => {
    const { types } = point();
    const other = types.indexOf("real");
    const own = types.findIndex((t: unknown) => Array.isArray(t) && t[0] === "object");
    for (const value of [[0, 7.5], [other, [0, 7]], [own, 0], [99, [0, 7]], [], null]) expect(written(value), JSON.stringify(value)).toContain("is not a value of its type");
  });
});

const SOURCE = `(real k 1 (>= 0) (<= 10))
(real m (* 2 k))
(bool shown true)
(func twice ((real x)) (let ((y (* 2 x))) (* y k)))
(scene s
  (group g (circle c (r (twice m))) (circle d (r 1) (x c.x)))
  (circle|none e (r 1) (x (let ((q (* k k))) (+ q q))))
  (exists-when e shown))
(animation grow () (move k (to 5) (duration 1)))
(canvas v s (on-click c (grow)) (on-drag d (as p) (move k (to (. p 0)))))
(slider ks k (from 0) (to 10))
(readout r f'k = {k:.1f}')
`;

let figure: File;
beforeAll(() => {
  figure = compile(SOURCE);
});

/** A copy of the figure with one change. */
function changed(change: (doc: File, at: (name: string) => File, type: (written: unknown) => number) => void): File {
  const doc: File = structuredClone(figure);
  const type = (written: unknown) => {
    const found = doc.types.findIndex((t: unknown) => JSON.stringify(t) === JSON.stringify(written));
    return found >= 0 ? found : doc.types.push(written) - 1;
  };
  change(doc, (name) => doc.objects[idIn(doc, name)], type);
  return doc;
}

const ofKind = (doc: File, kind: string): File => doc.objects.find((o: { kind: string }) => o.kind === kind);

describe("the runtime refuses a .mtpc", () => {
  it("whose figure passes the checks", () => {
    expect(corruptProblem(figure)).toBe(null);
  });

  const cases: [string, string, Parameters<typeof changed>[0]][] = [
    ["that reads an entry that it does not hold", "there is no entry 999", (_, at) => {
      at("m").value.bound = ["read", 0, 999, null];
    }],
    ["that reads an attribute that the entry does not have", "has no container", (_, at) => {
      at("d").attrs.x = { type: 0, bound: ["read", 0, 0, "nope"] };
    }],
    ["that reads a shape as a variable", "has no container null", (doc, at) => {
      at("m").value.bound = ["read", 0, idIn(doc, "c"), null];
    }],
    ["with a bound expression known when compiling", "is not folded", (_, at, type) => {
      at("m").value.bound = ["value", type("real"), 2];
    }],
    ["with a bound entry known when compiling", "is not folded", (doc, at, type) => {
      at("m").value.bound = ["object", type(["object", "circle"]), idIn(doc, "c")];
    }],
    ["that calls a function with too many arguments", "has other parameters", (_, at, type) => {
      at("m").value.bound = ["call", type("real"), 0, [["value", type("real"), 1], ["value", type("real"), 1]], {}];
    }],
    ["that calls a function that it does not hold", "there is no function 5", (_, at, type) => {
      at("m").value.bound = ["call", type("real"), 5, [], {}];
    }],
    ["whose function reads a name that is not bound", 'no binding of "zz" is around it', (doc, _, type) => {
      doc.functions[0].body = ["local", type("real"), "zz"];
    }],
    ["with a let name bound again inside its binding", "is bound again", (_, at, type) => {
      const one = ["value", type("real"), 1];
      at("m").value.bound = ["let", type("real"), [["q", one], ["q", one]], ["local", type("real"), "q"]];
    }],
    ["with an attribute missing", 'the attribute "r" is missing', (doc, at) => {
      delete at("c").attrs.r;
      delete doc.defaults.circle?.r;
    }],
    ["with an entry that is a member of two groups", "is a member and has another parent", (doc, at) => {
      at("s").members.push(idIn(doc, "c"));
    }],
    ["with a member that has another parent", "is a member and has another parent", (doc, at) => {
      at("g").members.push(idIn(doc, "shown"));
    }],
    ["with an entry that is its own parent", "it is its own parent", (doc, at) => {
      at("s").parent = idIn(doc, "g");
    }],
    ["with two entries of one kind and name", "another circle has the name c", (_, at) => {
      at("d")["full-name"] = "c";
    }],
    ["with a target attribute that the entry does not have", "has no container", (doc, at) => {
      at("ks").target = [[idIn(doc, "c"), "nope"]];
    }],
    ["with a listener that is not in a view", "the parent of a listener is not a view", (doc) => {
      ofKind(doc, "on-click").parent = idIn(doc, "s");
    }],
    ["with an ease that is a function that it does not hold", "there is no function 9", (doc, _, type) => {
      ofKind(doc, "on-click").movement[2].ease = ["function", type(["function", [type("real")], type("real")]), 9];
    }],
    ["with a type that it does not hold", "there is no type 999", (_, at) => {
      at("k").value.type = 999;
    }],
    ["with a type written twice", "the type is listed twice", (doc) => {
      doc.types.push(structuredClone(doc.types[0]));
    }],
    ["with a type before one inside it", "does not come before it", (doc) => {
      doc.types.push(["list", doc.types.length + 1], "complex");
    }],
    ["with a starting value outside the range of its type", "is not a value of its type", (_, at) => {
      at("k").value.free = 11;
    }],
    ["with a bool that is not a bool", "is not a value of its type", (_, at) => {
      at("shown").value.free = "yes";
    }],
    ["with a color that is not a color", "is not a value of its type", (_, at, type) => {
      at("c").attrs.fill = { type: type("color"), free: [2, 0, 0, 1] };
    }],
    ["with a value of none in a type that does not hold none", "is not a value of its type", (_, at) => {
      at("k").value.free = null;
    }],
  ];

  for (const [what, words, change] of cases)
    it(what, () => {
      const doc = changed(change);
      // A change that breaks the schema would test the schema and not these checks.
      expect(schemaProblem(doc)).toBe(null);
      expect(corruptProblem(doc)).toContain(words);
    });
});

describe("the runtime's checks of a value against the conditions of its type", () => {
  it.each([
    ["(ratio n 1/2 (<= 2/3))", [3, 4]],
    ["(ratio n 1/2 (one-of 1/2 1/3))", [1, 4]],
    ["(int n 1 (<= 9007199254740993))", "9007199254740994"],
    ["(point n [0 0] (one-of [0 0] [1 2]))", [1, 1]],
    ["(string n 'ab' (length 2))", "abc"],
  ])("%s refuses %s", (source, bad) => {
    const d = compile(source);
    expect(schemaProblem(d)).toBe(null);
    expect(corruptProblem(d)).toBe(null);
    d.objects[idIn(d, "n")].value.free = bad;
    expect(corruptProblem(d)).toContain("the .mtpc is corrupt");
  });
});
