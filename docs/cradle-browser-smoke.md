# Cradle browser smoke check — 29 November 2026

Earlier sections below are historical checks of the previous release. The current Wardrobe / Hamper / Appointments check is recorded separately at the end.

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

## Wardrobe, hamper and appointments release smoke check

Observed November 29, 2026 on the hosted Streamlit app in Chrome, using synthetic garments and a sample pickup location. Public implementation: `6886051285172f6a7e99f1c919686e7a8a8ba56a`; private runtime: `036aa8510719ef594805699bd240bfb442ef070b`. These are manually observed integration and interface checks, not a scored model-quality benchmark.

| Flow | Observed result |
|---|---|
| Migrated wardrobe | Existing version-1 garments loaded. Care entries remained; wear/ownership metrics were absent. Unspecified historical care correctly showed Last cleaning: Not recorded. |
| Add garment entry | Wardrobe + opened only Take a photo, Upload a photo and Enter details manually. No generic care-action menu. |
| Chat scope | Ask Cradle opened with Wardrobe: All. The White cotton shirt card's Ask Cradle action attached that garment, selected it in the context selector, and focused the input without making a model call. |
| Care guide | Card action made one live request. `read_wardrobe` and `retrieve_care_guides` were visible in Understand. Response used the confirmed cotton shirt label and cited `[LABEL]` and `[A06]`; it distinguished an unspecified historical care entry from a known cleaning method. Trace `run_385ab79ca82d4b21`: gpt-6-luna, 6.2 seconds, 7,228 input tokens, 321 output tokens. |
| Hamper | Add to hamper changed the card to In hamper and displayed one garment. Clicking In hamper opened the same item's review, rather than adding a second copy. |
| Review before booking | Selected Wash & fold, December 4, 2026, Evening (4–8), sample location and notes. Review displayed all details and a separate Confirm demo pickup control. The item remained in the hamper until confirmation. |
| Confirm pickup | Confirm demo pickup created one local demo appointment, cleared the booked garment from the hamper and recorded the exact deterministic action in Understand (`run_4e50aae2bf1c480d`). No cleaner was contacted. |
| Book again | Copied the garment, service, preferred window, location and notes. Pickup date was blank and required a new selection. This draft was closed without booking a duplicate. |
| Persistence / cleaning history | Reload retained the demo appointment and empty hamper. The cotton shirt still had one care entry and Last cleaning: Not recorded. Booking did not invent a cleaning event. |
| Phone-width layout | At a 390 × 844 browser viewport, inspected Appointments, scrollable booking form and Ask Cradle. Controls and composer fit the phone, with Understand beneath. Form fields and prefilled values were readable. Keyboard activation dismissed the form; automated pointer targeting within nested mobile iframes was inconsistent, so physical-touch interaction is not established by this check. |

Not covered: real-device touch/keyboard behavior, new live image extraction, the new model-generated pickup proposal path, real provider availability/payments, broad model accuracy, or repeated multi-turn reliability. The deterministic proposal and booking contracts have separate pytest coverage. One sourced care answer demonstrates integration, not universal care suitability.

## Two-screen checkout and AI navigation refinement

Observed November 29, 2026 against public implementation `e77377ceb4454404075f0ca2ed0a4b7fdbf81865` and hosted runtime `fd21591a838cf51daaa79e5d97b36bd4d718d5dd`. Frontend refinement only; the previous 63/192 software-test reports retain their original source revision. No new model call or AI-quality evaluation was made for these interface checks.

- With Wardrobe selected, only Wardrobe had a filled background and `aria-current=page`; Ask Cradle was transparent with violet text, sparkle and AI label. With Ask Cradle selected, only that destination was filled, in violet. Its chat header explicitly said AI assistant.
- Added the synthetic cotton shirt, opened Hamper, and changed its service. The cart reopened with the saved service and one garment.
- Continued directly to Checkout, which combined pickup fields, order summary and confirmation. Entered December 6, afternoon window, sample location and notes; Edit hamper → change service → Checkout preserved all four pickup values.
- Confirm demo pickup saved one appointment and cleared the booked hamper item. Understand recorded the deterministic action (`run_efb86279e010488e`). No provider or payment action occurred.
- Book again opened Checkout directly with service, window, location and notes copied, and a blank pickup date. This draft was closed without another booking.
- At 390 × 844, visually checked violet AI navigation, header, composer, and the checkout summary/confirmation controls within the scrolling phone. This remains a browser viewport check, not physical-device touch testing.

JavaScript syntax and whitespace checks passed. A subsequent small presentation fix clears a stale success notice when changing navigation or opening garment chat; it does not change booking or agent contracts.


## Inline Cart in Appointments

Observed November 29, 2026 in hosted Chrome. Public source `74e02780389e2ae17e3897469fb9cff68f0edeca`; runtime `c553b062152814349138c89a0514fd7046c40aee`. These checks used saved synthetic examples and a sample location; no provider, payment or new model request was involved.

- **Navigation:** Wardrobe Book a pickup opened Your cart inside Appointments. Appointments had `aria-current=page`, bottom navigation stayed visible, and no booking dialog opened. Cart and Checkout were the only booking steps.
- **Standard booking:** Selected Wash & fold without any garments. Checkout combined date/window/location/notes and the editable summary. Edit cart → Checkout retained entered details. Confirm demo pickup saved an appointment with `items=[]` and `services=["wash_fold"]`, then returned to the appointments list. Trace `run_da0b7ddd322e4264` recorded the deterministic action.
- **Order again:** Expanded Order again inside Cart. The saved December 10 demo booking appeared with Add to cart. Selecting it restored its service, location, window and notes, with a blank required date; no appointment was automatically created. Trace `run_1691348a67c746cc` recorded `reuse_appointment`.
- **Saved garments:** Expanded Add saved garments and added White cotton shirt. The checkout summary separated the general Wash & fold service from the selected garment’s Let the cleaner advise service.
- **Draft recovery:** Changed pickup notes and fully reloaded the app. Book a pickup → Checkout retained the service, optional garment, location and edited notes. The unconfirmed date remained blank.
- **Responsive check:** Inspected the inline cart at desktop and 390 × 844 viewport sizes. Content scrolled within the phone; Appointments remained visibly selected with bottom navigation available. This is not physical-device testing.

The accompanying `results/cradle-inline-cart-tests.json` records 75 passing Cradle software tests, including four new order-reuse cases. Earlier suite totals and model checks above remain historical. UI automation reported a transient checkbox mismatch during the server rerender; the subsequent DOM state confirmed the saved checked value and enabled Checkout button. No repeat click was needed.
