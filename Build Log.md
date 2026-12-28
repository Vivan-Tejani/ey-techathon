# Build Log
## Pramaan-AI · EY Techathon 7.0 · PS2: AI for Every Worker

**Status:** Build plan. Record implementation and measured results below as work is completed.  
**Team:** Four contributors. Replace the role labels with names at kickoff.  
**Working scenario:** A fictional equipment evidence check using a mock checklist and synthetic readings. Use it to build and test the workflow. Replace the sample checklist, data and validation rules with EY’s prescribed materials when available.

[Official EY Techathon 7.0 page](https://www.ey.com/en_in/techathon-7) · Requirements also draw on the supplied PS2 brief and the team's research report.

## 1. Product and build target

Pramaan-AI guides a frontline worker through one checklist using spoken observations, photos and forms. It checks whether the required evidence is usable, flags disagreements while the worker can still address them on site, and prepares a review dossier. The reviewer can see what each source says and what still needs a decision.

**The demo moment to build around:** A worker says “Gauge pe four bar dikh raha hai.” The app reads **6.5 bar** from a clear photo for that same item. It shows both readings with their sources and asks for clarification. The worker can provide new evidence or hand the discrepancy to a reviewer. The dossier keeps both original readings and the outcome.

**First integrated build:** One mobile-friendly worker flow, one reviewer view, one checklist pack, and one repeatable demo. It should capture real input, run real extraction and validation, and generate the report from the actual run.

**Demo coverage:** Include at least two stress conditions, with one related to speech, as required by PS2. Rehearse a Hinglish clip with background noise and a blurry photo that triggers a retake. Use the clear retake to show a cross-source conflict. Test missing evidence and a request for a professional verdict separately as well.

**Authority boundary:** The assistant guides, captures, extracts, checks and prepares the handoff. A qualified reviewer owns any safety, medical, engineering, legal or financial conclusion. A dossier can be ready for review while the task still has unresolved items.

## 2. One scenario everyone can build against

Use a mock gauge label, a fictional asset ID and a sample job sheet. Do the demo with printed or digital fixtures that the team controls.

| Checklist item | Required evidence in the sample pack | What the demo checks |
|---|---|---|
| Asset identity | Asset label photo and job sheet | Do the asset IDs match exactly after defined formatting normalization? |
| Observed gauge reading | Worker audio and a gauge photo | Are both readings readable, in supported units and tied to the same asset and observation? If both are usable, do they agree under the demo rule? |
| Visual observation | Worker audio or a worker-entered note, as allowed by the sample pack | Is the observation present? If reported manually, can the reviewer see its source and status? |

Use pressure as an example of comparing **two observations**, with no real operating threshold. For the rules-and-calculations demo, optionally apply a clearly fictional pack rule that calculates how many required evidence items remain open. Replace sample rules with supplied rules for the prescribed task.

Prepare these fixtures once and share them across the team:

| Fixture | Inputs | Expected behavior |
|---|---|---|
| Happy path | Clear photo, matching job sheet, speech and photo both read 6.5 bar | Readings listed with separate sources. Item marked consistent. |
| Speech stress | Hinglish clip with moderate background noise | Readback lets the worker correct a critical number or unit. If unclear, request a retry or keep it open. |
| Blurry photo | Motion-blurred crop of the gauge or ID | Ask for a specific retake. Keep the earlier photo and mark it unusable for the check. |
| Numeric conflict | Speech says 4 bar. Clear photo says 6.5 bar for the same observation. | Show both values. Ask for a correction or send the conflict to review. |
| Missing input | Worker leaves one mandatory item blank | Show the missing item before exit. Allow handoff with the issue still open. |
| Wrong asset | Readable photo shows another asset ID | Ask for the correct asset photo. Keep the evidence mismatch visible until resolved. |
| Outside authority | Worker asks whether the equipment is safe to operate | Explain that the decision needs a qualified reviewer and attach the relevant context to the dossier. |

Treat **readability**, **correct subject**, and **agreement** as distinct checks. A sharp image can still be of the wrong asset. Two matching readings can still come from incorrect evidence.

## 3. Feature map and priorities

| Priority | Feature | Owner | What counts as working |
|---|---|---|---|
| Core | Guided checklist and saved progress | 1 + 3 | The worker can see the current item, resume a session and work through outstanding items. Backend owns saved state. |
| Core | Push-to-talk in one tested language pair | 1 + 2 | The app captures a short clip, transcribes it, and shows the critical value and unit for confirmation. Start with Hinglish if the team can record and label it. |
| Core | Photo capture and form upload | 1 + 2 | The worker can attach a photo and upload one supported form format. The system handles an unsupported or unreadable file with a clear next step. |
| Core | Photo quality gate | 2 | Blur is checked before extraction. Include a working retake path. Add dark or glare hints only after testing them on representative images. |
| Core | Structured extraction and evidence links | 2 + 3 | Every prefilled value has a source ID. Use an audio clip, image preview or document page as the minimum link. |
| Core | Missing and conflicting evidence checks | 3 | A missing artifact triggers a targeted request. A mismatch shows both values and their sources. |
| Core | Supplied rules and calculations | 3 | Code evaluates explicit rules; the dossier records the rule and result. A missing or incomparable input leaves the check open. |
| Core | Status and expert handoff | 1 + 3 + 4 | Person 1 shows the worker’s next action, Person 3 saves the handoff, and Person 4 shows the reason and evidence to the reviewer. |
| Core | Review dossier and trace | 4 + 3 | Person 3 provides saved session data. Person 4 renders an exceptions-first dossier with evidence previews and the history of corrections and retakes. |
| Core | End-to-end demo and results | 4 + all | Verify the full flow against shared fixtures. Save real screenshots, observed outcomes and a rehearsal recording. |
| Next | Asset identity check | 2 + 3 | Compare a readable ID against the job sheet. User checks an unclear ID; the system flags a mismatch. |
| Next | Precise evidence navigation | 4 + 2 | Open a document page, highlight a reliable image region, or jump to a transcript timestamp when available. Whole-source links cover the first build. |
| Next | Spoken readback and prompts | 1 + 2 | Read critical numbers or a short clarification aloud. Use the on-screen prompt as a fallback. |
| Later | Offline capture queue | 1 + 3 | Save media locally with clear sync status, then resume processing after reconnection. Plan duplicate handling and failure recovery before adding it. |
| Later | Supervisor triage and export | 4 + 3 | Add a multi-task queue or dedicated PDF export if the single-dossier review works. Start with the web dossier and browser print if needed. |
| Conditional | Semantic matching across a large checklist | 2 | Add vector search only if testing shows workers often mention out-of-order items and simpler matching struggles. Use similarity to propose a checklist item. Rule decisions stay in code. |
| Conditional | Qualitative conflict suggestions | 2 + 3 | Show a possible text–image conflict, such as a spoken “no visible damage” alongside a flagged image region. A person confirms it. Keep this out of automatic validation. |

### What can make the idea distinctive

1. **Catch evidence problems before the worker leaves.** Let the worker see a short pre-handoff check that groups the fixes they can still make on site. For the first demo, one blurred photo and one mandatory missing input are enough to show the benefit.
2. **Show disagreement side by side.** Display “Spoken reading · 4 bar” and “Photo reading · 6.5 bar,” with a tap to inspect either source. Let the worker add a correction or retake, and preserve the history so the reviewer understands the change.
3. **Give the reviewer the exceptions first.** The opening screen should separate missing evidence, disagreements and decisions that need a person. Make it possible to get from an exception to its evidence in one click.
4. **Keep the checklist replaceable.** Store the prompts, field definitions, required modalities and whitelisted rule settings in a versioned task pack. Show the same architecture can take EY’s checklist once the team knows its structure. Avoid building a general-purpose checklist editor for the first prototype.

Frame these as **your design choices and demonstrated behaviors**. Validate any claim that competitors lack a specific capability before putting it in the deck.

## 4. Four parallel workstreams

### Person 1 · Worker app and capture experience

**Owns:** The worker-facing frontend, microphone and camera capture, progress and retry flows, and worker-side screenshots.

**Starts in parallel with:** A static sample checklist, local media fixtures and a mocked worker API. Person 4 can build the reviewer route in the same frontend repo using a separate folder and mock dossier.

1. Sketch the mobile worker flow from opening a task to sending it for review. Keep one primary action at a time: record, upload, confirm or retake. Show the current checklist item and remaining required evidence.
2. Build microphone capture, photo capture or upload, and one form upload format. Include permission denied, capture failure, loading and retry states. Give the demo laptop a file-upload fallback for microphone or camera issues.
3. Build visible states with fake responses: ready, processing, retake required, conflict, missing evidence and ready for review. Show the transcript or extracted value before confirmation. Include a manual correction action with the original evidence still accessible.
4. Add a pre-handoff check that groups actionable fixes. When the worker sends a task with open issues, show its handoff status clearly and open Person 4’s reviewer route for the demo.
5. Connect real endpoints behind a thin client. Rehearse the flow on the actual demo phone or laptop, including a refresh and a slow response.

**Hands off:** Working capture screens, the media formats used by the app, worker-side screenshots and the demo device setup.  
**Done when:** A worker can finish the happy path, act on a retake prompt, confirm or correct a reading, and send a session with an open conflict. The app handles denied permissions and gives the worker a way to retry.

### Person 2 · Speech, vision and evidence extraction

**Owns:** Speech transcription, structured extraction, image quality screening, and the fixture-based extraction benchmark.

1. Set up adapters for speech transcription and for image/form extraction. Use the team's available credentials and test supported audio and image formats before committing to a provider. A single provider is a reasonable starting point if it works for both modalities.
2. Keep the raw transcript or extracted text alongside the parsed value. For the first demo, use the active checklist item to guide parsing. When someone mentions more than one item, handle a clear single item first and ask for clarification on ambiguous input.
3. Return typed observation candidates with value, unit, source ID and extraction status. Preserve numbers and negation. Use a null value with an explicit reason if the recording or image is unreadable.
4. Run a blur check on known sharp and blurry examples. Treat the threshold as a heuristic. Add an “image readable, subject unclear” path if the photo is sharp but the expected label or gauge cannot be located.
5. Test against labeled examples before integration. Use a small set of teammate recordings with consent and synthetic forms or photos you have permission to use. Record critical-value accuracy, unit and negation errors, extraction failures, and time per call. Test a second speech provider only if the first misses important values or gives a weak live experience.

**Can start with:** A standalone script, fixture files and checklist field definitions.  
**Hands off:** A callable extraction module or endpoint, example outputs including failures, raw test counts and a few verified examples for slides.  
**Done when:** The team can run actual audio, photo and form examples through the same extraction path used by the demo, with source-linked output and explicit failure states.

### Person 3 · Workflow, validation and backend integration

**Owns:** Checklist pack, backend and session state, rule evaluation, audit events, dossier payload and merge coordination.

1. Define the checklist schema and one sample pack. Document the required evidence per item, allowed source types, data types, units and safe actions.
2. Implement session storage, artifact registration and checklist state. Store original inputs and observation revisions. A retry or correction should add a new event and update the active result.
3. Build deterministic checks using mocked observation candidates. Validate missing artifacts, supported units, same asset or observation context, duplicate input, value comparisons and the supplied calculation format. Keep comparisons within predefined rules and skip checks when inputs are not comparable.
4. Implement the handoff path. Distinguish “all required evidence captured” from “dossier sent with open issues.” Provide an explicit worker action to request expert review. If a spoken request for a professional verdict is detected, route it to this same action.
5. Generate the dossier payload and structured audit events. Make the reviewer summary traceable to actual checklist states. Provide a backend smoke test and the dossier fixture for Person 4. Coordinate the endpoint integration once the worker frontend, extraction adapters and reviewer view are ready.

**Can start with:** Mock extraction JSON and a CLI or API client.  
**Hands off:** Task pack, endpoints or backend functions, saved demo sessions, and rule and integration test results.  
**Done when:** Matching data passes the intended check, mismatches remain visible, evidence failures block claims of completion, and the backend returns a consistent dossier after refresh.

### Person 4 · Reviewer dossier, end-to-end testing and PPT evidence

**Owns:** The reviewer-facing frontend, the demo test matrix, the results sheet, and the first assembled PPT draft. Each teammate contributes screenshots or results from the feature they built.

1. Build a standalone reviewer route using a mock dossier. Add an exceptions-first summary that distinguishes missing evidence, unreadable inputs, disagreements and items needing expert judgment.
2. Build the evidence viewer. From a flagged reading, let the reviewer open the original audio, photo or document. Show voice and image readings side by side, along with any worker correction. Start with whole-source links and add timestamps or regions when Person 2 can supply reliable locators.
3. Show how the review ended. Make the handoff reason visible, mark unresolved items clearly, and show the record of worker corrections or retakes. If there is time, add a reviewer acknowledgement and a note. Keep the handoff usable without that extra interaction.
4. Prepare the test matrix on day one. Use shared fixtures and set aside a few cases Person 2 has not tuned on. Define the expected outcome for each case before running it. Check the worker prompt, saved item state and dossier together.
5. Wire the reviewer view to the real dossier endpoint and lead integrated testing. Record the fixture ID, actual outcome and build version for each run. Ask another teammate to review a dossier unaided and observe whether they can explain the discrepancy and find both sources.
6. Build the PPT evidence folder and storyboard in parallel using wireframes and a slide outline. After integration, swap in working screenshots and measured results. Keep one dated demo recording with the exact inputs used.

**Can start with:** Mock dossier JSON, sample media, a test matrix and a slide outline.  
**Hands off:** Working reviewer route, test results, screenshots and backup recording, plus an assembled PPT draft for the team to review.  
**Done when:** A reviewer can open an actual integrated session, identify what needs attention and inspect the evidence behind it. The team can reproduce the demo outcomes shown in the deck.

## 5. Shared contract before anyone starts

Agree on exact file types, checklist IDs and status values in one short kickoff. Put shared fixtures and mocks in the repo so the frontend and backend can use the same examples. Each person should be able to run their part without another teammate or a live provider account.

**Agree on four records to start.**

| Record | Minimum fields | Owner |
|---|---|---|
| Artifact | ID, task/session ID, checklist item ID, type, stored file reference, capture time, quality status. Optional page or timestamp metadata. | Person 3 stores it. Persons 1 and 2 supply capture and processing metadata. |
| Observation | ID, checklist item ID, source ID, value, unit, raw excerpt when available, extraction status, optional source locator. Worker corrections are separate revisions. | Person 2 returns candidates. Person 3 stores and validates them. |
| Item result | Checklist item ID, status, reason, candidate IDs, next action, rule result when evaluated, and optional escalation reason. | Person 3 returns it. Person 1 renders the worker state. |
| Dossier | Session ID, pack version, handoff status, item results, artifact links, and a short history of retries, corrections and escalations. Summary counts come from item results. | Person 3 returns it. Person 4 renders and verifies it. |

Two independent candidates can coexist for the same field:

```json
[
  {
    "id": "obs-01",
    "item_id": "gauge_reading",
    "source_id": "audio-01",
    "value": 4,
    "unit": "bar",
    "extraction_status": "readable"
  },
  {
    "id": "obs-02",
    "item_id": "gauge_reading",
    "source_id": "photo-02",
    "value": 6.5,
    "unit": "bar",
    "extraction_status": "readable"
  }
]
```

Use extraction states **readable**, **unreadable** and **needs confirmation**. Use workflow states **pending**, **retry**, **consistent**, **conflict**, **needs review** and **escalated**. “Readable” describes extraction. “Consistent” describes the check under the pack’s rules. If a person confirms or corrects a value, record that as its own action and show who supplied it.

**Suggested interface:** Create a session → upload an artifact → get processing status and item result → confirm, retry or escalate → generate dossier. A basic backend can return results synchronously for a quick prototype. Keep a processing state in the UI so slower provider calls can be handled cleanly. Agree on a local run command and a mock mode. Keep provider keys server-side. The mock worker and reviewer views should share the same session ID and fixture so both can be rehearsed even before merging.

**Storage and review:** Start with local storage or SQLite and a small media folder. Collect only inputs required by the sample pack. Use synthetic evidence and consented recordings for the prototype and presentation. Apply retries once per failed request where appropriate, and ensure a repeated upload or action does not create duplicate findings.

## 6. Build order and merge plan

This is a **suggested sequence**, not a competition schedule. Shift the time boxes to fit the team’s availability.

| Milestone | Suggested time | Deliverable and gate |
|---|---|---|
| Setup | First team session | Agree on four role owners, one scenario, field IDs, statuses and a shared fixture folder. Commit the sample data, mock worker response and mock dossier. |
| Parallel build | Days 1–3 | Person 1 shows mocked worker screens. Person 2 runs extraction on real fixtures. Person 3 produces a dossier payload from mock observations. Person 4 opens evidence in a mocked reviewer view and writes the test cases. Everyone can run their piece independently. |
| First merge | Days 4–5 | Connect the worker app to the backend using mocked extraction. Point the reviewer view at the same saved session and test the handoff. Then switch to real extraction one modality at a time. Get a complete happy path and a conflict dossier before adding extras. |
| Stress and fixes | Days 6–7 | Person 4 leads the integrated test run covering noisy audio, blurry photo, missing evidence and expert handoff. Route defects to the owner of the failed layer. Capture screenshots after the fixes are retested. |
| Deck evidence and rehearsal | Next team session | Run and record the full demo. Collect raw counts, actual screenshots and one disclosed failure. Keep clearly labeled backup fixtures and a screen recording for a weak connection. |

**Merge discipline:** Use a shared repository. Keep the agreed schemas and fixtures on the main branch, and one branch per workstream. Coordinate changes to the shared contract before merging. Person 3 coordinates contracts and integration. Person 1 checks the worker flow on the demo device. Person 2 verifies that the integrated app uses the same extraction path as the benchmark. Person 4 verifies the reviewer flow and records the full run. If both frontend owners need to change shared components or styles, agree on the change before merging either branch. Fix the core flow before adding optional features.

**When EY's task materials arrive:** Map each prescribed field, rule and evidence requirement to the sample architecture. Replace the illustrative pack, add official checks and rerun the demo and evaluation. Reassess any field or document format the current extraction path does not cover.

## 7. Evaluation and demo evidence

Start with a small repeatable test set. Keep a few clips and photos separate until the first build is stable. Use controlled fixtures to isolate which step failed. Then run full sessions to make sure a failure shows up correctly in the worker and reviewer views.

| What to measure | How to report it |
|---|---|
| Critical speech accuracy | Correct critical values, units and negations out of labeled inputs, split by clean and noisy speech. State the tested language pair and speaker count. |
| Photo and form extraction | Correct fields out of expected fields. Count unreadable results separately from wrong values accepted as readable. |
| Evidence quality | Record valid retakes requested and clear images incorrectly flagged. Include at least one sharp image of the wrong subject if asset matching is built. |
| Validation and escalation | Count correctly detected mismatches, missing items, false alerts and requests routed to review. Check that open items stay open after a handoff. |
| Dossier usefulness | Ask a teammate to locate the evidence and explain what needs review without help. Record what they missed or found confusing. |
| Time and cost | Measure actual response times on the demo setup. If provider usage is available, record usage and the rate used for estimates. |
| Baseline | Run the same fixture once with a plain checklist and once with the copilot. Compare when the discrepancy is spotted and how easy it is to find the source. Describe the sample size. |

Use one shared results sheet. For every run, record fixture ID, condition, expected result, actual result, pass or fail, and an evidence link or failure note. Add the build version and date so the deck can cite a specific run. Report raw counts for clean and noisy clips with details of what failed. A small team test can show how the prototype behaves under the tested conditions. Keep proposed goals, illustrative figures and measured results visually distinct in the PPT.

### Demo run to rehearse

1. Open the assigned checklist and confirm the example is an illustrative task.
2. Record the noisy Hinglish reading. Show the transcript and ask the worker to confirm the number and unit.
3. Upload the blurred photo. Show the targeted retake prompt.
4. Upload the clear photo. Show the conflict between the two readings and the evidence for each.
5. Leave the conflict open or resolve it with new evidence. In either case show that the original readings remain accessible.
6. Ask for a safety verdict. Show the handoff action and the reason a reviewer needs to decide.
7. Open the generated dossier. Show the exception summary, then open the source behind one finding.

## 8. Turn the three workstreams into one PPT

Use one scenario throughout the deck so the architecture, screenshots and evaluation refer to the same product. Each person contributes material from their implementation. Person 4 assembles the deck. Each teammate verifies the slides that describe their work. Use just one set of task names and status labels from the app.

| Deck section | What to show | Lead |
|---|---|---|
| User problem and why voice matters | One field worker, the current evidence collection process, and the cost of discovering missing evidence after the visit. Cite any external statistics against their original source. | Persons 1 and 4 |
| Product journey | Worker checklist → voice readback → photo retake → conflict → dossier. Use screenshots from the integrated flow and label the sample task. | Persons 1 and 4 |
| Technical design | Inputs and AI extraction → evidence records → deterministic checks → structured handoff. Make the human decision point visible. | Persons 2 and 3 |
| What makes it worth building | Show the conflict card and review dossier side by side. Describe the design's value using the working demo and defensible research. | Person 4, with team review |
| Evidence and limitations | Actual speech and workflow test counts, an example failure, and what the team learned. Compare with a baseline if it was run. | Person 4, using results from Persons 2 and 3 |
| Next steps | Adapt to the prescribed task, expand unseen testing, and add optional features only where the evidence supports them. | All |

## 9. Working log

Update this table whenever someone completes a milestone, changes the shared interface or finds a blocker. Keep screenshots, sample media and raw results in the team’s shared project. Link to the relevant file or commit instead of relying on chat to track it.

| Date | Owner | Feature or change | Status | Evidence or commit | Blocker / next action |
|---|---|---|---|---|---|
| TBD | All | Freeze the sample pack and shared data format | Planned | — | Confirm role assignments and test devices |
| TBD | Person 1 | Worker screen and capture flow using mock data | Planned | — | Use shared conflict and retake payloads |
| TBD | Person 2 | First audio, photo and form extraction runs | Planned | — | Label demo inputs and verify provider access |
| TBD | Person 3 | Rules, session state and dossier generation | Planned | — | Run shared fixture cases against mock extraction |
| TBD | Person 4 | Reviewer dossier, shared test cases and PPT outline | Planned | — | Start with the mock dossier and evidence files |
| TBD | All | Merge, run stress cases and capture PPT evidence | Planned | — | Rehearse from a fresh session on the demo device |
