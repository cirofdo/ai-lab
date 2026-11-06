---
name: notes-keeper
description: Save quick notes to local Markdown files, one file per topic. Use when the user explicitly asks to save a note, idea, to-do, discovery, movie, recipe, or anything they want to remember.
---

# notes-keeper

Use the `notes-keeper` MCP server to save notes the user explicitly asks to keep.
The server exposes two tools: `append_note` and `list_topics`.

## When to use

Use it when the user says things like:

- "save this", "note this", "remember this"
- "add this to my to-dos"
- "jot down this idea"

Do not save notes on your own. Only when the user asks.

## Choosing the topic

1. If the topic is not obvious, call `list_topics` first. Reuse an existing name
   instead of creating a near-duplicate (`churn` vs `churn-rate`).
2. Use a short topic name. Accents and spaces are normalized by the tool
   (`"Métricas"` becomes `metricas`, `"To Dos"` becomes `to-dos`).
3. If the topic is ambiguous, ask one short question. Example:
   "Which topic? e.g. churn, to-dos, or inbox".
4. If the user does not want to choose, pass an empty topic (`""`). The note
   goes to `inbox`.

## Writing the note

- Keep the useful context from the conversation, but make it concise.
- Write in the user's language.
- Do not invent facts, names, dates, or commitments.
- Multi-line content is allowed; the tool indents extra lines under the bullet.
- The tool adds the date. Do not put the date in the content.

## After saving

- Confirm in one short sentence and mention the topic file, for example:
  "Saved to `churn.md`."
- The tool returns the file path. Use it in the confirmation.

## Boundaries

- Do not save the same note twice.
- Do not create a new topic when an existing one fits.
- This tool only appends. Do not claim to edit or delete old notes.
- Never write to the notes files directly; always use the MCP tool.
