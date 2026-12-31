# mathterpiece docs

mathterpiece (mtp) is a small language for math figures that readers can drag, slide and play. You
write a figure in a `.mtp` file. The `mtp` compiler checks the file and writes a `.mtpc` file, and
a JavaScript runtime draws it on any web page.

- The [quickstart](quickstart.md) has every step from installing mtp to a figure on your own page.
- The [examples](examples.md) are ten short figures, each with its source, to copy and change.
- The [forms](forms/index.md) have a page each, with small examples.
- [Figures that run by themselves](loops.md) shows how to write a simulation or a small game.
- [Write figures with an AI agent](agents.md) shows how to teach the language to an agent.
- The [specification](https://spec.mtp-lang.org) has every form and every rule of the language.

```{toctree}
:maxdepth: 1
:hidden:

quickstart
examples
Simulations <loops>
AI agents <agents>
forms/index
```
