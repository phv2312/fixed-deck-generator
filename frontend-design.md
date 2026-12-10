# Frontend design brief

This brief guides a UI review and the fixes that follow it. It adds to the rules in
[docs/rules/frontend/](./docs/rules/frontend/README.md). When this brief and a rule disagree, the
rule wins. Then write down the conflict.

## Reference product

Use the Genspark AI Slides workspace as the visual reference. Take its layout, its density, and
how it shows work. Do not copy its colors, its brand, or its text.

What to take from the reference:

| Area | Reference behavior |
|---|---|
| Workspace layout | The chat is on the left. A narrow column of numbered slide thumbnails is in the middle. A large slide view is on the right. The selected thumbnail has an outline. |
| Header | The deck title is on the left. A few small actions are on the right, such as Present, Export, and History. Each action is a small outlined button with an icon and a short label. |
| Tool calls in the chat | Each tool call is one compact row: an icon, the tool name in bold, and a one-line description in a secondary color. The description is cut with an ellipsis. The row shows no input or output. A small "View" action shows details only when they help. |
| Reasoning | The model's thinking is one quiet line, "Thinking process", with a chevron. It is closed by default. |
| Secondary actions | Actions are small and quiet. Large filled buttons are rare. One primary action for each screen. |
| Empty states | One message and one action. The action does not repeat a button that is already on the screen. |

## Feedback to fix

These items come from the owner of the product. Each item must be fixed.

1. **Projects page, no projects.** The page shows "New deck" twice: once in the header and once in
   the empty state (`features/projects/components/ProjectsView.tsx`). Show one action only.
2. **Project page, tool calls.** A running tool needs a spinning loading icon, so the user knows that
   work is in progress (`features/chat/components/ToolRow.tsx`, `ToolStatusMark.tsx`). Show which tool
   runs. Do not show the input and the output in detail. Follow the reference row above. Respect
   `prefers-reduced-motion`, and do not use color alone to show a state.
3. **Project page, "Add slide" button.** The button below the slide list is too large and too heavy
   (`features/deck-editor/components/SlideList.tsx`). Make it smaller and quieter, so that it does not
   compete with the slides.

## Review checklist

For each screen (projects, project with interview, project with a built deck):

- Name the one element that is the focus of the screen. Report a screen with no focus or with two.
- Find any action or text that is on the screen twice.
- Find any control that is larger or louder than its importance.
- Check that running work always shows motion or a clear "in progress" state.
- Check the rules in [ui-quality.md](./docs/rules/frontend/ui-quality.md): keyboard path, focus ring,
  contrast, narrow width, texts in `texts.ts`.
- Compare the screen with the reference table above. Report each large difference.

Report each finding with the file, what is wrong, why it matters, and a proposed fix. Sort the
findings by impact on the user.
