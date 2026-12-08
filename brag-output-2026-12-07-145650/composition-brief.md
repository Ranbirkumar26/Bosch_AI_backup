# Hyperframes Composition Brief: LogPulse Day 1 Milestone 1

## Objective
Create a short demo video for LogPulse showing Day 1 Milestone 1: setup and exploration.

## Output
- Composition directory: `brag-output-2026-12-07-145650/composition/`
- Rendered video: `brag-output-2026-12-07-145650/brag.mp4`
- Format: landscape - 1920x1080
- Duration: 20 seconds

## Source Material
- Project root: `/Users/tarry/.codex/visualizations/2026/12/07/01a24f45-2bd9-7643-80c9-febe689ba1bd`
- Primary files read: `frontend/index.html`, `frontend/src/App.tsx`, `frontend/src/styles.css`, `README.md`
- Product name: LogPulse
- Tagline: Predictive incident intelligence
- Key UI moment: the single workspace UI with dataset controls, log viewer, and Exploration panel.
- Copy that must appear:
  - Day 1 Milestone 1
  - Setup & Exploration
  - Load and explore dataset
  - Understand log format and structure
  - Identify key services, events, and metrics
  - Ready for agents

## Creative Direction
- Tone preset: polished
- Creative direction: serious hackathon demo recorder
- Interpretation: show the product doing the milestone work, with clear explanatory captions.
- Angle: prove milestone completion, not final anomaly logic.
- Hook: "Day 1 Milestone 1 is real."
- Outro: "Ready for agents."
- Avoid:
  - Generic SaaS language
  - Abstract filler visuals
  - Claims about production monitoring

## Visual Identity
- Background: `#f5f1ea`
- Text: `#1d2522`
- Accent: `#0b6f68`
- Display font: Inter, system-ui
- Body font: Inter, system-ui
- Visual references: LogPulse brand mark, left dataset panel, central workspace, right Exploration panel, chips, summary cards.

## Storyboard
Use `brag-plan.md` as creative contract.

Scene summary:
1. Milestone hook - 4s - title plus three setup bullets.
2. Load dataset - 4s - simulated dataset select and run action.
3. Inspect schema - 4s - field chips appear in Exploration panel.
4. Identify signals - 4s - services, events, metrics cards populate.
5. Milestone proof - 4s - final checklist and "Ready for agents."

## Audio
- Audio role: warm professional bed with sparse UI accents.
- Audio arc: low bed throughout, lighter under text-heavy moments, final hit at checklist.
- Music: `happy-beats-business-moves-vol-11-by-ende-dot-app.mp3`
- Music treatment: volume around 0.14, no voiceover, fade below final lockup.
- Music cue guidance: bundled cue preset. Use strong cues near 1.60s, 5.80s, 8.96s, 12.65s, 17.91s only where readability survives.
- Audio-reactive treatment: none.
- Audio-coupled moments:
  - Scene 2 run button click
  - Scene 3 field chip sequence
  - Scene 5 final checklist
- SFX selection guidance: sparse clicks/drop/bong from bundled interface SFX.
- Exact SFX choice: implemented in composition from copied bundled assets.
- Audio files: copied into `composition/assets/`.

## Hyperframes Instructions
- Show actual product UI concepts from LogPulse, not generic slides.
- Keep text readable.
- Keep duration 20 seconds.
- Run `npx hyperframes check`.
- Render to `../brag.mp4`.
- Extract best poster and bake it into frame 0.
