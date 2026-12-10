(world-model)=
# World model

This page defines the {term}`world model` of a source, the {term}`compiled model` that the compiler
writes for it, and the {term}`live model` that the runtime builds from the compiled model. What
{term}`values <value>`, {term}`variables <variable>`, {term}`attributes <attribute>` and
{term}`objects <object>` are is defined in {doc}`data-model`, and the scene and its shapes in
{doc}`scene`.

## The world model of a source

This rule exists to define what the {term}`compiler` builds from one source.

```{rule} what-a-world-model-holds
The world model of a source is every variable, type and object that the
{term}`declarations <declaration>` of the source create ({numref}`declarations-and-bindings`), and
every declaration of an imported file that the source uses ({numref}`mtpc-imported-declarations`).
```

So the world model holds every copy that a `foreach` makes and every shape that `(M …)` declares for
a motif `M`, as the expand step writes them out ({numref}`compile-steps`).

## The compiled model

This rule exists to define the compiled model, the only file that passes from the compiler to the
{term}`runtime`.

```{rule} compiled-model
The {term}`compiled model` of a world model is the .mtpc that the compiler writes for its source
({numref}`compiler-input-output`). It holds every object of the world model, and for each
{term}`container` its value or its expression.
```

## The live model

This rule exists to define the live model, the world model that the runtime draws and changes while
a page is open.

```{rule} live-model
The {term}`live model` is the world model that the runtime builds from one compiled model
({numref}`runtime-builds-live-model`), with the current value of each container. A page holds one
live model for each compiled model that it loads.
```

## What reads and writes the live model

This rule exists to fix what may read the live model and what may write to it.

```{rule} live-model-access
The live model holds the value of every container of the world model while a page is open, and
nothing else holds them. A {term}`view` reads the live model and never writes to it. Only a
{term}`writer`, which is a control or a listener, writes to it. A script of the page reads the live
model and never writes to it ({numref}`script-reads-values`).
```
