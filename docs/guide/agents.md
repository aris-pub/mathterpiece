# Write figures with an AI agent

The mathterpiece skill teaches an AI agent to write figures in mtp. A skill is a folder of text files that an agent reads when a task needs them. This one has the language, patterns to start from, the usual mistakes, and how to put a figure on a page.

## Install the skill

You need the `mtp` command, since the agent checks each figure with it:

```sh
uv tool install mathterpiece
```

Then copy the skill to the folder where your agent looks for skills. For Claude Code, this is `~/.claude/skills`:

```sh
git clone --depth 1 --branch v0.3.0 https://github.com/aris-pub/mathterpiece
mkdir -p ~/.claude/skills
cp -R mathterpiece/skills/mathterpiece ~/.claude/skills/
```

To have the skill in one project only, copy it to `.claude/skills` in the folder of the project. Other agents that read skills have a folder of their own for them. An agent without skills can read the same files: tell it to start with `skills/mathterpiece/SKILL.md`.

The skill describes the version of mtp with which it was released. When you install a new version of mtp, copy the skill of that version too.

## Ask for a figure

Name mathterpiece in your request, and state what the reader changes and what the reader should see. For example:

- "Make a mathterpiece figure of the Taylor polynomials of the sine. The reader adds one term at a time and sees over which stretch the polynomial follows the curve."
- "Make a mathterpiece figure of a triangle whose corners can be dragged. Show the three angles, and that their sum stays at 180 degrees."

The agent writes a `.mtp` file, checks it with `mtp check`, and looks at the figure in a browser when it has one.

## Check the result

`mtp check` finds a circle whose radius may be negative, but no wrong mathematics. So before you publish a figure:

- Run `mtp build NAME.mtp`, open `build_NAME/index.html`, and try each control up to both of its ends.
- Compare a few numbers with ones that you know.
- Look at the figure on a phone.
- Read the source. It is short, and each number in it should have a reason.

## See also

The [quickstart](quickstart.md), the [examples](examples.md) and the [forms](forms/index.md).
