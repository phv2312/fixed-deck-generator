[← Architecture](README.md)

# Programs

A program is a short Python script that an agent writes for one goal of the user. The script gives work to model agents. The code is in `decks/programs/` and `decks/agents/research/`. The user starts a program with **Nghiên cứu**, apart from the chat. A program does not change the deck.

```mermaid
sequenceDiagram
    participant U as User
    participant P as Programs
    participant A as Program author
    participant S as Script (sandbox)
    participant R as Researcher
    U->>P: goal
    P->>A: goal and slide outline
    A-->>P: script
    P->>S: start
    loop each call
        S->>P: task or ask (one JSON line)
        P->>R: prompt, when the journal has no answer
        R-->>P: answer
        P-->>S: answer
    end
    S-->>P: result
    P-->>U: result
```

## Parts

| Part | Job | Code in `decks/` |
|---|---|---|
| `Programs` | Starts, pauses, resumes and stops programs. Counts tokens. | `programs/services.py` |
| `ProgramSession` | Runs the script once: serves its calls, keeps the journal, applies the limits. | `programs/session.py` |
| `ProgramRunner` | Starts the process of the script. | `programs/runner.py` |
| Child | Gives the script `task`, `ask`, `args` and `result`. It runs only in the sandbox. | `programs/child.py` |
| Program author | Writes the script. Its only tool is `read_skill`. | `agents/research/` |
| Researcher | Answers a `task`. Its only tool is `fetch`. | `agents/research/` |

An `ask` is one model call without tools. The six patterns (Workflow, Loop, Audit, Deep research, Migrate, Gather) are the files in `agents/research/skills/`. The author reads one when it needs it.

## The sandbox

The script is hostile input. The server never runs it in its own process. It runs `python -I -S -B` under `/usr/bin/sandbox-exec`, with an empty environment.

| The profile allows | All other things are denied |
|---|---|
| Start this Python. Read its standard library, `/usr/lib` and the entry `/`. | Other files, each write, the network, new processes, signals, services of the system, shared memory, semaphores and message queues. |

The rule `(deny process-info*)` is necessary. Without it, a script reads the environment of the server with `sysctl`, although the profile denies by default. A test guards this.

| Limit | How |
|---|---|
| File size, open files | `setrlimit` in the child, before the script runs. |
| Silence | The server stops a script that waits for no call and sends nothing. |
| Output | The server counts the bytes of the protocol. |
| Memory and CPU time | macOS enforces no memory limit, and at the CPU limit it only sends a signal that a script can ignore. Thus the server reads both with `ps` each half second. |

System V objects stay after their process and can use up the machine. `(deny ipc-sysv*)` does not stop them, so the profile denies their system calls by number.

A script can learn whether a path of the host exists, for example with `os.access`. It cannot read the file, its size or the names in a folder other than `/`. The loader needs the entry `/`, and the profile does not try to hide this.

A platform without `sandbox-exec`, such as Linux, runs no program: the start gives `ProgramsUnavailableError`. There is no unsandboxed fallback. A container runner can replace the class: it needs only `start`.

## Journal and bounds

The key of a call is a hash of its kind, prompt, schema and earlier calls, plus the number of times that the script asked the same. The journal keeps each answer, also a failed one. After a restart, the script runs from its start and the journal answers the calls that ended. A call that was in flight is made again.

A program waits with a question for the user in three cases. **Chạy tiếp** continues it. Each other answer stops it.

| Case | Cap |
|---|---|
| The calls (`task` and `ask` together) reach the bound. | `PROGRAM_CALLS` |
| The project or the program used its tokens. | The project budget and `DECKS_RUN_TOKEN_BUDGET` |
| The model service failed. | |

One call that uses more than `DECKS_TASK_TOKEN_BUDGET` gives no answer.

A delete of the project cancels its program first.

Programs cannot be nested. A project has one program at a time, a researcher has no tool that starts one, and the protocol of the script has no message for it.

## Fetch

The server holds the connection of `fetch`. It accepts `http` and `https` on their normal ports. Each address of the host must be public, and an IPv6 address must be in `2000::/3`, and the connection goes to the address that was checked. Each redirect is checked again. The size and the time of a page are limited. The answer says that the content is data.

A page can still try to steer a researcher, for example to put the goal or slide titles into another URL. Only the prompt is against this.

## Limits against the requirements

| Requirement | What the code does | Why |
|---|---|---|
| FR-31: a container | A macOS sandbox profile. | The machine has no container engine. `sandbox-exec` is deprecated by Apple, but it works. |
| FR-31: an agent writes the script | A separate author agent. The user starts it, not the deck agent. | A tool of the deck agent would break FR-11. |
| FR-34: search and fetch | Only fetch. | There is no search service. |
| FR-33: Migrate | The result is one instruction for each slide. The user gives it to the chat. | A script and web content must not change the deck without the user. |
