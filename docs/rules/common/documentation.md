# Documentation

## README

Update `README.md` when you add a command or a feature.

## Language

Write `AGENTS.md` and each file in `docs/` in ASD-STE100 Simplified Technical English. Use short sentences, the active voice, and one instruction per sentence. Keep code, paths, and technical names as they are.

## Diagrams

A diagram helps a reader to see the high level fast. Use Mermaid. Select the type from the question of the reader.

| The reader asks | Diagram | Mermaid |
|---|---|---|
| Who calls whom, and in which order, in one case? | Sequence diagram | `sequenceDiagram` |
| Which parts exist, and how do they connect? | Component diagram | `flowchart` |
| Which states can one thing have, and what changes them? | State diagram. Use a table when the arrows cross. | `stateDiagram-v2` |
| Which steps and decisions does one process have? | Flow diagram | `flowchart` |
| Which data holds which data? | Entity diagram | `erDiagram` |
| Which facts do many items have? | No diagram. Use a table. | |

- Answer one question in each diagram.
- Split a diagram that has more than about seven boxes, or that mixes two questions.
- Prefer a sequence diagram to a numbered list when a flow has more than two participants.
- Fix a wrong diagram. Do not delete it only because it is wrong.
