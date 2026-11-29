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

## Hosted release smoke check

The approved runtime was deployed to the existing Streamlit host on November 29, 2026, from private runtime commit `4b7799accf6afb964094ddbb9ae3769b141dfc31`. The live interface reported `gpt-6-luna` in both observed conversation traces. These two turns are a connectivity and workflow check, not a scored quality benchmark.

- **Care guidance:** “How should I care for this garment?” with the synthetic navy sweater selected called `read_wardrobe` and `retrieve_care_guides`. The answer repeated the recorded cold-hand-wash/no-bleach/dry-flat/cool-iron label, cited `[LABEL]`, and cited `[W02]` for a wool-suitable detergent. Trace `run_8fd1f6fa395349ad` reported 9.2 seconds, 6,562 input tokens and 298 output tokens.
- **Follow-up action:** “Remind me to check this sweater on December 3, 2026.” called `read_wardrobe` and `prepare_action`, displaying the selected sweater, date and Confirm action button. Trace `run_bcc78a71af164bd7` reported 3.9 seconds, 6,139 input tokens and 182 output tokens. Care plan showed **No reminders yet** before confirmation.
- **Confirmed mutation:** After selecting Confirm action, Care plan displayed the December 3 sweater check, and Understand recorded a deterministic `create_reminder` mutation (`run_92103829ace14636`), without an additional model call. This saved a browser-local test reminder; no external calendar alert or cleaning booking was created.

A live image/OCR check was not completed: the browser's download policy blocked acquiring the embedded sample image as an upload fixture. No private user photo was used. Photo accuracy, a labeled evaluation dataset, repeated multi-turn reliability, adversarial behavior and production monitoring remain unmeasured.
