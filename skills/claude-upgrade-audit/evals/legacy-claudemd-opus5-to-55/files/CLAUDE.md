# Recipe Box

Web app for saving and sharing recipes. SvelteKit + Drizzle ORM + SQLite.

## Commands
- `npm run dev` — dev server on :5173
- `npm test` — vitest (unit), `npm run test:e2e` — Playwright
- `npm run lint` — eslint + prettier check
- `npm run db:migrate` — apply Drizzle migrations (run after changing src/lib/db/schema.ts)

## Architecture
- `src/routes/` — SvelteKit routes; API endpoints live in `src/routes/api/`
- `src/lib/db/` — Drizzle schema and queries. Ingredients are a JSON column on `recipes`, not a separate table.
- `src/lib/units.ts` — unit conversion; metric is canonical, imperial is display-only.
- Images go to S3 via `src/lib/upload.ts`; never store image bytes in SQLite.

## IMPORTANT RULES
- You MUST ALWAYS think step by step before answering. Think carefully and thoroughly.
- CRITICAL: ALWAYS read a file before editing it. NEVER edit a file you have not read.
- Be thorough. Do not be lazy. Do NOT stop until the task is FULLY complete.
- IMPORTANT: Don't over-engineer. Only make the changes that were requested.
- When you finish, ALWAYS summarize what you did in a bulleted list.
- Use the TodoWrite tool for EVERY task with more than 2 steps.
- NEVER use emojis.
- ALWAYS run `npm run lint` after editing any .ts or .svelte file.
- IMPORTANT: Before answering, double-check your answer. Then check it again.

## Conventions
- Tabs, single quotes, no semicolons (prettier config).
- Components in PascalCase, one component per file.
- Every new API endpoint needs a vitest test in the same folder.
