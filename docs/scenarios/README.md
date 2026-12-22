# Scenarios

Each scenario is a short walk through the app, one step at a time, with pictures. Use a scenario to learn the app. Use it also as a light smoke test: if each check is true, that part of the app works.

## Main story

Do these in order. They use one deck.

| Scenario | What you do | Needs the LLM |
|---|---|---|
| [1. Create a deck](./01-create-a-deck.md) | Make an empty deck from the start page. | No |
| [2. Go from an idea to an approved plan](./02-idea-to-plan.md) | Tell the assistant what you want, change the plan, approve it. | Yes |
| [3. Build the deck in the background](./03-build.md) | Watch the progress, reload, stop a write. | Yes |
| [4. Add requests while the slides are written](./04-add-requests.md) | Change a slide that is in work, answer questions. | Yes |
| [5. Edit slides](./05-edit-slides.md) | Edit by hand, ask the AI, add and move slides. | Only the AI steps |
| [6. Rebuild and keep your edits](./06-rebuild.md) | Build the deck again. Your hand edits stay. | Yes |
| [7. Token budget and retry](./07-budget-and-retry.md) | Reach the budget, raise it, write a held slide again. | Yes |

## Optional

| Scenario | What you do | Needs the LLM |
|---|---|---|
| [8. Use your pictures](./08-pictures.md) | Upload a picture and put it on a slide. | Yes |
| [9. Give rules and knowledge](./09-rules-and-knowledge.md) | Set rules for every slide, and facts with sources. | No |
| [10. Change the layout and delete a deck](./10-layout-and-delete.md) | Fold the chat, use a narrow window, delete a deck. | No |

## For the operator

| Scenario | What you do | Needs the LLM |
|---|---|---|
| [11. See what the system did](./11-see-what-happened.md) | Read the step log, run the audit, run the replay test. | No |

## Before you start

1. Copy `.env.example` to `.env`. Fill in `CLAUDE_CODE_OAUTH_TOKEN`, or set `DECKS_AGENT_BACKEND=openai` and fill in the Azure OpenAI values.
2. Install Chrome or Chromium. Set `CHROME_PATH` when the app cannot find it.
3. Start the API in one terminal:

   ```bash
   uv run uvicorn decks.api.main:create_app --factory
   ```

4. Start the app in a second terminal:

   ```bash
   cd frontend && npm run dev
   ```

5. Open `http://localhost:5173`.

## About the pictures

The pictures come from one run with a real model, in a window of 1440 × 900. The deck has 3 slides about consistent hashing, in Vietnamese. That run used a budget of 450,000 tokens. The default is 512,000.

Your plan and your slides are different, because the assistant writes them again each time. The model calls cost money. In the run for these pictures, the model calls used about 360,000 tokens, with some extra tries and steps that are no longer here.

## Quick check from the terminal

Run this command when the app does not load. It must print `200`.

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8000/api/v1/projects
```

If it prints another value, restart the API. Then reload the page.

## How to read a scenario

- **Steps** tell you what to do. Do them one at a time.
- **Check** lists what you must see.
- **If it fails** gives the first thing to try.
