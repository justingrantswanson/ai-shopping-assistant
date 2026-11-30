# Run and host the assistant

## Recorded environments

The development container and saved tests use **Python 3.12**. The observed Streamlit Community Cloud deployment uses **Python 3.14**. The hosted interface was checked after deployment; no new paid response benchmark was run for this public source release.

The public app is the [AI Shopping Assistant](https://knowledge-navigator-zka6lg8b384rwspaxhsa5y.streamlit.app/?view=assistant). It is deployed from the original private development repository. This public repository is a separately reviewed snapshot, not an automatic deployment source.

## Local development or Codespaces

Open this repository in Codespaces; its dev container runs `scripts/bootstrap.sh`. For a local clone with Python 3.12:

```bash
git clone https://github.com/justingrantswanson/ai-shopping-assistant.git
cd ai-shopping-assistant
bash scripts/bootstrap.sh
bash scripts/start.sh
```

After bootstrap has completed once, only the start command is needed. Open port **8501**. The first retrieval downloads the pinned BGE model and builds local indexes. Stop the app with Ctrl+C and stop the Codespace when finished.

Saved report readers and raw retrieval experiments do not require OpenAI. The shopper's interpreted, relevance-checked conversations require enabled API access; without it the app withholds unchecked matches. Public-source access is not API access.

## Private configuration

Copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml` and enter your own API key privately. The destination is gitignored. For Streamlit Community Cloud, use the app's Secrets settings instead. Never put a key into a notebook, committed file or portfolio frontend.

The example records `OPENAI_MODEL = "gpt-6-luna"`, `OPENAI_REASONING_EFFORT = "none"`, `OPENAI_JUDGE_MODEL = "gpt-6.1-terra"` and `ENABLE_OPENAI = "true"`. Model availability depends on your API account; these are the IDs recorded for this build. API billing is separate from ChatGPT access.

The OpenAI Responses API uses `store=false`, a 4,096-output-token cap, a 60-second timeout and at most two SDK retries. General requests use up to three logical model calls, exact starters/checklists up to two, and opening a guide zero. Retries can add attempts. These bounds are not a spending cap.

There is **no application-level daily quota, durable spend limit or bot protection** in this prototype. Public visitors can trigger billable calls. A production operator would need access/abuse controls and usage enforcement appropriate to their budget. Prepaid credit and budget alerts are not application-enforced quotas.

## Host your own copy

In Streamlit Community Cloud, select your repository, branch `main` and entrypoint `app.py`. Use the recorded development runtime where available, install the pinned requirements and configure your private secrets. Validate a new deployment in its actual environment; the original hosted result does not verify another account's models, runtime or resource limits.

Commit the `assets/` directory with the Python files. The local model/index cache is disposable and can rebuild after a restart. Session conversation/filter state is temporary. Do not treat the hosted filesystem as durable storage.

After changing Python modules in an already-running Codespace, restart Streamlit; a page reload can retain a cached Pipeline instance.

## Notebook and evaluation use

Use the **Knowledge Navigator** Jupyter kernel installed by bootstrap. The build notebook performs local ingestion/retrieval and reads saved shopper traces; the evaluation notebook reads saved reports. Neither notebook makes paid API calls.

Evaluation scripts read environment variables, not Streamlit's secrets file. A deliberate new paid run can load local settings without printing credentials:

```bash
.venv/bin/python - <<'PYCODE'
import os, runpy, sys, tomllib
from pathlib import Path
settings = tomllib.loads(Path('.streamlit/secrets.toml').read_text())
for key, value in settings.items():
    if key.startswith(('OPENAI_', 'JUDGE_')):
        os.environ[key] = str(value)
sys.argv = ['scripts/run_portfolio_evaluation.py', '--with-llm', '--phase', 'comparison']
runpy.run_path('scripts/run_portfolio_evaluation.py', run_name='__main__')
PYCODE
```

That command makes paid calls and overwrites the corresponding exports. Preserve the historical reports before conducting a new study. Configure optional token rates for approximate dollar estimates; omitted rates remain unknown. Model-judged scores are not human judgments or commercial outcomes. See [findings](evaluation-results.md) and [evaluation plan](evaluation-plan.md).

## Portfolio presentation

The Pocket draft embeds the real assistant using:

`https://knowledge-navigator-zka6lg8b384rwspaxhsa5y.streamlit.app/?embed=true&view=assistant`

It also displays a separate architecture diagram, selected actual notebook code/outputs and evaluation findings directly on the page. The companion article and public source are supporting links. The Pocket draft remains unpublished until reviewed.

Streamlit views: `?view=assistant`, `?view=build`, `?view=evaluation`, `?view=evaluate-notebook`, `?view=architecture`, and developer `?view=diagnostics`.

This source/documentation release adds no new package, model or runtime stage. See [conversation behavior](conversation-experience.md), [relevance contract](relevance-filtering.md) and [release provenance](public-source-release.md).


## Live notebook views

See [live-notebooks.md](live-notebooks.md) for the shared-session Understand panel for traceability and debugging, sourced methodology, offline evaluation and notebook reproducibility. Saved benchmark results remain distinct from visitor requests.
