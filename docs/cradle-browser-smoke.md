# Cradle browser smoke check — 29 November 2026

Environment: managed local Streamlit preview in Chromium. Synthetic examples only. No model API key was configured; no live AI call was made. These observations are separate from the pytest suite and from model-quality evaluation.

| Flow | Observed result |
|---|---|
| Startup and desktop interface | Cradle Assistant, Wardrobe, Care plan, and Understand panels rendered. No stretched phone frame. |
| Record a wear | The sample sweater changed from 4 to 5 recorded wears; cost per recorded wear changed from $24.50 to $19.60 for its synthetic $98 price. The dated entry appeared in history and the confirmed action appeared in Understand. |
| Create reminder | A December 3 care check appeared in Care plan for the selected sweater. |
| Reload persistence | The 5-wear count and the dated reminder survived a full page reload through browser storage. |
| Complete reminder | Mark complete changed the reminder to Complete and recorded the action in Understand. |
| Manual garment entry | A new test scarf saved with unknown material, date, price and condition preserved as unknown/empty rather than guessed. |
| Missing AI configuration | Manual preview badge appeared; selecting care guidance displayed a clear unavailable-AI message while record and reminder operations remained usable. |
| Calendar preparation | Add to calendar produced a visible Download calendar event link. Download completion and external calendar notification delivery were not verified. The .ics format has separate deterministic tests. |

Not covered by this smoke check: camera permissions, real image extraction, uploaded-file round trips, cross-browser storage restrictions, mobile device behavior, live care answers or repeated model scenarios. Portfolio page desktop/mobile checks are separately performed in its own build.
