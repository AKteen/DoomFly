# Demo video script (about 6.5 minutes)

Record in your own voice. Open the deployed app a minute early so the Render backend is awake.

## Demo (about 5 minutes)

**0:00 – 0:30 · Introduction**
"This is Doomfly, a drone security analyst. A property owner doesn't want to sit and watch footage from the gate. Doomfly watches the clip, logs what happened, raises alerts, and answers questions."

**0:30 – 1:15 · Upload a clip**
Drop in `clip1_walk_past.mp4` and choose the "Walk past once" sample telemetry. Click Analyse clip.
"The backend samples one frame every two seconds, matches each one to the drone's GPS position, and asks a vision model what it sees."

**1:15 – 2:00 · Events**
Show the summary and the event grid. Open a frame.
"Each event has a time, a zone, a description, and the objects detected with their colour, action and direction. A single walk past in the afternoon is just logged, so there are no alerts."
Filter by Person and by time.

**2:00 – 2:45 · Night alert**
Open the midnight version of the same clip.
"This is the same footage with a midnight start time. Now a high-severity night alert appears, with a recommended action."

**2:45 – 3:30 · Loitering and repeat passing**
Open the second demo.
"Here a person passes three times and stands still for about 25 seconds. That triggers loitering and repeat passing."
Click an alert time to show the frame.

**3:30 – 4:00 · Bike**
Open the third demo.
"A rider on a bike is counted as one bike. The direction is recorded, and when the same bike comes back there's a low-severity repeat vehicle alert."

**4:00 – 4:40 · Chat**
Ask "Was anyone at the gate, and when?" and then "What should I do about the alerts?"
"The analyst searches the stored records and cites the exact frames it used."
Click a citation.

**4:40 – 5:00 · Simulation**
Switch to Simulate and show a preset.
"You can also test scenarios with text frames, which go through the same rules."

## Process (about 1.5 minutes)

**5:00 – 5:30 · Architecture**
Show the README or the architecture section of the report.
"React on Vercel talks to FastAPI on Render. OpenCV extracts frames, Groq runs the vision and language models, Postgres stores events, and Cloudinary stores images."

**5:30 – 6:00 · Rules and tests**
Show `backend/app/rules.py` and a passing pytest run.
"The rules are pure functions, so each one is tested on its own."

**6:00 – 6:30 · Working with an AI coding agent**
Show `DEVLOG.md` and mention one or two things you had to correct.
"Next I'd add a proper job queue, user accounts and live streaming. Thanks for watching."
