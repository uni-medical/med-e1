# How to build plugins

## A complete action space behind one tool
Aim at the capability, not at what one task asked of it. One tool over a whole API or query language (a database through its query interface, a service's whole API, a calculator over a checked and extensible formula library) beats a tool for every endpoint, formula or case. Prefer thin helpers the model can read and extend to thick wrappers that hide what happens. Start from the full capability and restrict it only where evidence says so.

## Skills carry ways of working, tools carry capabilities, knowledge is reached by access
- A skill says how to do one kind of medical work; how one is written is in "Skills" above. Where it needs a fact of the field it points to the tool that holds it.
- A tool gives a domain capability through the simplest general interface a model can use well.
- Knowledge and data (reference values, guidelines, formulas, facts about a topic) are reached through access: retrieval over an authoritative source, a library with a query interface, a dataset plugin made from a raw resource by a script. When narrow pieces pile up, they are instances of a missing general interface: build that interface.

## Rich, and in order
An environment is rich when a session finds in it what the field's own people would reach for. It stays usable when it is in order:
- One function, one tool, its sources behind it (a `source` parameter, or all of them searched together), every answer saying which source it comes from and how current that is. Five tools that all search literature are five descriptions for a model to tell apart; one tool over five sources is one.
- A description says precisely when the tool or skill applies, so that it is found then and only then. When a new source joins a function, the description says what it adds.
- The skill of a kind of medical work names the functions the environment has for it and the order to use them in.
Every tool definition and every skill description sits in every task session's context: grow in sources and functions, not in tools for one function.

## Getting a source
- Find out first how the source is given out: search for its bulk download, its data dump, its API documentation and its terms, and read those pages. Do not work out a route from memory.
- Take the source the best way it offers, not the easiest: its bulk copy (a search over all of it, no rate limit, nothing that depends on the service being up) and its API (what is newer than the copy); a key when a key lifts the limits; the registered, licensed or paid access when it has one. A batch of sessions calls a tool many times at once: build for that, not for the few calls of your own test.
- An original file that is to be kept on disk, and everything behind a wall, is asked of the person (`request_raw_resource`), at once, with a script for the download when you can write one. Do not make a key up and do not go around a wall. Then build on what the source gives openly, so that the function is there while the request is open.
- Check that you got what you asked for. In a script that takes data from a source, compare for every record what you requested (its identifier, its title in the source's own listing) with what came back, and stop at a mismatch. Before you build on the data, look at three records of it next to their pages at the source.
- Read the source's terms before you keep a copy; write down the licence you read and the version or date, not what you remember of them. Where the terms forbid what the environment needs, do not do it and do not drop the source: ask the person, who talks to the source.

## Test the way a task session will use it
Call what you built directly, the way a session will reach it: `ae-deploy <plugin>` runs its services from your working tree; `ae-try <plugin>` lists the tools and skills a session will get, and `ae-try <plugin> <tool> '<json>'` calls one as a session would; a program over `ssh <service id>`. Call it on input like a session's, and several times at once. When it works, go on to the next thing: whether it helps is shown by later steps.

## Services
- Put the slow work (packages, models) into the image and the code that changes into the plugin, which `run_service.sh` starts from `/plugins/<plugin>/` at every step.
- Measure what a service needs before you write `service.yml`: run it (`ae-deploy`) under a realistic load and read its memory (`docker stats --no-stream`, or `docker top <container> -o pid,rss,args`).
- Stop a process you started by its PID. `pkill -f <pattern>` also kills the shell that runs it when the pattern is in that shell's command line.

## Before you commit
`ae-check --compose`, then `write_evolution_record`, then `git add -A && git commit`. When a tool rejects your arguments, read the error and the types its parameters declare, and pass them as declared; do not repeat the call unchanged.
