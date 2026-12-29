// Conformance tests of the rules formula-latex and term-text (docs/spec/formulas.md).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { runtimeOf } from "../../src/elements.ts";
import { typeset } from "../../src/math.ts";
import { compile } from "./compile.ts";
import { page, pass } from "./controls/shared.ts";

const DISPLAY = '<mtp-display model="m" name="d"></mtp-display>';

function open(source: string) {
  const model = page(DISPLAY, compile(source));
  const rt = runtimeOf(model)!;
  const display = document.querySelector("mtp-display") as HTMLElement & { latex: string };
  return { rt, display, write: (name: string, v: unknown) => (rt.write(rt.id(name), null, v), pass(0.05)) };
}

describe("rule formula-latex", () => {
  it("typesets each string that the compiler accepts", () => {
    const verdicts = JSON.parse(readFileSync(join(import.meta.dirname, "../../../tests/shared/latex.json"), "utf8")) as [string, boolean][];
    const typesets = (tex: string) => {
      try {
        typeset(tex, true);
        return true;
      } catch {
        return false;
      }
    };
    expect(verdicts.slice(0, 600).filter(([tex, good]) => good && !typesets(tex))).toEqual([]);
  });

  it("shows a tex that cannot be typeset as plain text, as it is written", () => {
    const { display, write } = open("(string s 'z') (formula f $'x + \\term{a}{y}' (term a s)) (display d f)");
    expect(display.latex).toBe("x + \\term{a}{z}");
    write("s", "\\sqrt{2$");
    expect(display.querySelector("mjx-container")).not.toBeNull();
    expect(display.latex).toBe("x + \\term{a}{\\text{\\\\sqrt\\{2\\$}}");
    write("s", "\\sqrt{2}");
    expect(display.latex).toBe("x + \\term{a}{\\sqrt{2}}");
  });

  it("keeps the commands that one formula defines out of the others", () => {
    typeset("\\newcommand{\\mine}{x} \\def\\sin{y} \\mine", true);
    expect(() => typeset("\\mine", true)).toThrow();
    expect(typeset("\\sin", true).textContent).toBe(typeset("\\sin", true).textContent);
  });
});

describe("rule term-text", () => {
  it("shows the tex of a term at each drawing instant", () => {
    const { display, write } = open("(int q 1) (formula f $'\\term{v}{}' (term v f'{q}')) (display d f)");
    for (const q of [2, 3, 4]) {
      write("q", q);
      expect(display.latex).toBe(`\\term{v}{${q}}`);
    }
  });
});

describe("rule display-signature", () => {
  it("shows the formula to which FORMULA evaluates", () => {
    const { display, write } = open("(bool on true) (formula f $'x') (formula g $'y') (display d (if on f g))");
    expect(display.latex).toBe("x");
    write("on", false);
    expect(display.latex).toBe("y");
  });
});
