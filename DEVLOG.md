# Development log

## 28 Dec 2026: Initial build

**Asked:** Build the Drone Security Analyst Agent from the spec in `PLAN.md`, with separate local, example and deploy env files for the backend and frontend, a proper `.gitignore`, Render and Vercel deploy config, 21st.dev components, the Manrope font and icons.

**Decided:** Build the whole app in one pass instead of phase by phase. Git setup and pushing are done by hand.

**Built:** FastAPI backend, rule engine and tests, React dashboard, demo telemetry and simulation presets, preload script, report draft and video script.

**What the agent got wrong and fixed during the build:**
- The dashboard briefly showed a finished analysis with an incomplete list of events. Polling now loads events and status together.
- The chat panel scrolled out of view. Its container is now sticky on wide screens.
- The 21st.dev file dropzone rejected valid drags when only file extensions were allowed, and labelled selected files as "Uploaded". Both were corrected.
- Choosing a telemetry file after picking a sample would have cleared the file list. Fixed before testing.

**Limits hit:** The free 21st.dev plan allowed two component installs, so the file dropzone and chat input came from there and the rest are matching shadcn-style components.

**Still to verify with real credentials:** Groq responses, Supabase storage, Cloudinary uploads and the deployed app.

## 28 Dec 2026: Branding

**Asked:** Rename the project to Doomfly, use the provided logos and set the wordmark in Eurostile Extended Bold.

**Changed:** Renamed the app, added the emblem to the header, empty state and favicon, and styled the wordmark. Eurostile Extended Bold is a paid font, so Michroma is bundled as a fallback.

## Next entries

<!-- Date, what you asked, what the agent got wrong, what you changed. -->
