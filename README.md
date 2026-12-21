# HealthBot

See a patient education answer alongside the workflow route, supporting sources and timing. Starter scenarios use curated replays. Keep personal health information out of the public demo.

**[Open HealthBot](https://shanu1110.github.io/HealthBot-Patient-Education-Assistant/)** · **[Interactive walkthrough](https://shanu1110.github.io/Portfolio-Shanu/demos/#healthbot)** · [Engineering decisions](#engineering-decisions) · [Test evidence](#test-evidence) · [![CI](https://github.com/Shanu1110/HealthBot-Patient-Education-Assistant/actions/workflows/contracts.yml/badge.svg)](https://github.com/Shanu1110/HealthBot-Patient-Education-Assistant/actions/workflows/contracts.yml)

[![HealthBot portfolio walkthrough](https://raw.githubusercontent.com/Shanu1110/Shanu1110/565ebdc1edb3c3e1246a00e0241858684d1cdcb6/previews/healthbot.png)](https://shanu1110.github.io/Portfolio-Shanu/demos/#healthbot)

## Engineering decisions

The browser receives server-sent events so it can show progress before the final answer. This requires a streaming backend. The static frontend alone cannot run live searches. Starter replays keep demonstrations repeatable and cannot establish live answer quality.


## Which graph is running?

| Entry point | Registered nodes | What it does |
| --- | ---: | --- |
| [Interactive lesson](main.py) and [notebook](HealthBot.ipynb) | 15 each | Ask for a topic, retrieve information, present a summary, offer a quiz and close the session. The final two registrations are `summarize_results` and `end_session`. |
| [Web backend](backend/workflow.py) | 5 | Run the guardrail check, query router, retriever, grader and response synthesizer. Conditional routes can skip steps. |

These counts include named application nodes only. LangGraph START and END are excluded. A 13-node description omits the last two registrations in the interactive graph. The web demo uses a separate graph.

## Test evidence

[GitHub Actions run](https://github.com/Shanu1110/HealthBot-Patient-Education-Assistant/actions/runs/50651572331) · **5 tests passed** · 55% statement coverage across `backend/app.py` and `backend/workflow.py`. The run includes a downloadable JUnit report. Coverage applies only to the named code.

From `backend/`, install `python -m pip install -r requirements.txt pytest` and run `python -m pytest -q test_stream_contract.py`. [Offline checks](backend/test_stream_contract.py) cover input validation, selected routing phrases, stream completion and cost arithmetic. Clinical accuracy and live provider behavior remain unevaluated.

## Architecture

```mermaid
flowchart TD
    UI["GitHub Pages · Next.js static export"]
    API["FastAPI · Render or Cloud Run"]
    Guard["Guardrail check"]
    Route["Query router"]
    Search["Trusted-source retrieval"]
    Grade["Clinical evidence check"]
    Answer["Response synthesis and grounding"]
    Urgent["Immediate emergency notice"]

    UI -->|"GET /health and POST /api/chat/stream"| API
    API --> Guard
    Guard -->|"Emergency"| Urgent
    Guard -->|"Continue"| Route
    Route -->|"Emergency"| Urgent
    Route -->|"Education"| Search
    Route -->|"Out of scope or demo-only configuration"| Answer
    Search --> Grade --> Answer
    API -->|"SSE · tokens, evidence, and telemetry"| UI
```

## What the showcase reports

- **Starter replay** uses three normalized, curated scenarios from memory. It makes zero model or search calls, including on the first request. Timings reflect the actual local replay. Curated sources have no retrieval relevance score.
- **Live requests** use the original project's trusted-domain Tavily approach and plain-language education prompts covering understanding, treatment options, and next steps. The clinical evidence step removes duplicate and empty excerpts. Sources that were actually retrieved supply the citation IDs.
- **Telemetry** shows API-side time to first response text, full stream latency, provider-reported model tokens, estimated GPT-4o-mini model cost, and a model-generated estimate of how well the sources support the answer. Cost excludes Tavily and hosting. Unavailable metrics display a dash.
- **Emergency handling** takes a deterministic route for matched red flags before either provider is contacted. The demo is educational and the phrase-based guardrail only covers selected symptoms. For urgent care, call your local emergency number. Keep personal health details out of the public demo.

## Run locally

From the repository root, run:

```sh
docker compose up --build
```

Open [http://localhost:3000](http://localhost:3000). The backend listens at [http://localhost:8000/health](http://localhost:8000/health). To enable live requests, copy `.env.example` to `.env`, add `OPENAI_API_KEY` and `TAVILY_API_KEY`, then recreate the services. Set `OPENAI_BASE_URL` only if you use an OpenAI-compatible endpoint such as Vocareum.

For development without Docker, use Python 3.13 and Node 20.9 or newer. Run the backend and frontend in separate terminals:

```sh
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload --port 8000
```

```sh
cd frontend
npm ci
npm run dev
```

Set provider variables in the backend shell for this setup. Run `npm run build` in `frontend` to generate `frontend/out`. Next.js embeds `NEXT_PUBLIC_BASE_PATH` and `NEXT_PUBLIC_API_URL` at build time.

To inspect raw SSE frames:

```sh
curl -N http://localhost:8000/api/chat/stream \
  -H 'Content-Type: application/json' \
  -d '{"message":"I have sudden chest pain radiating to my left arm."}'
```

## Deploy on Render's free tier

1. In the Render Dashboard, select **New → Web Service** and use the public Git repository `https://github.com/Shanu1110/HealthBot-Patient-Education-Assistant`. Use `main` after merging the showcase or select its review branch for a preview.
2. Select **Docker** and the **Free** instance type. Set **Root Directory** to `backend`, **Dockerfile Path** to `./Dockerfile`, and **Docker Build Context Directory** to `.`. Set the **Health Check Path** to `/health`. A connected repository can also use the `render.yaml` Blueprint at the root.
3. Use the Render HTTPS service origin as `NEXT_PUBLIC_API_URL` in GitHub. Leave the provider keys unset for the three curated scenarios and the emergency guardrail.

Free instances sleep after 15 minutes of inactivity and can take about a minute to wake. The frontend pings the backend in the background when opened.

[Render free-tier limits](https://render.com/docs/free) · [Render Docker services](https://render.com/docs/docker)

## Alternative deployment on Google Cloud Run

1. Select a billed Google Cloud project with the gcloud CLI. Enable Cloud Run, Cloud Build, Artifact Registry, and Secret Manager.

   ```sh
   gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com
   ```

2. For live answers, create Secret Manager secrets named `healthbot-openai-key` and `healthbot-tavily-key` with your provider keys. Grant the Cloud Run runtime service account `roles/secretmanager.secretAccessor` on those two secrets. For starter-only hosting, omit the `--set-secrets` and `--service-account` flags below.

3. From the repository root, deploy the backend source directory. Replace `RUNTIME_SERVICE_ACCOUNT` with the service account email and choose your region.

   ```sh
   gcloud run deploy healthbot \
     --source backend \
     --region asia-south1 \
     --allow-unauthenticated \
     --timeout 75 \
     --max-instances 1 \
     --service-account RUNTIME_SERVICE_ACCOUNT \
     --set-secrets OPENAI_API_KEY=healthbot-openai-key:latest,TAVILY_API_KEY=healthbot-tavily-key:latest
   ```

4. Save the HTTPS service origin and verify `GET /health`. The default rate limit uses the socket peer, so clients behind a proxy can share a bucket. Configure `TRUSTED_XFF_HOPS` only when your ingress guarantees a known number of rightmost forwarded entries through all permitted paths. If that guarantee is unavailable, enforce per-client limits at a managed edge such as Cloud Armor. Configure a Redis `RATE_LIMIT_STORAGE_URI` before relying on application limits across instances. Public endpoints can consume paid provider quota. For an open portfolio demo, starter-only hosting works without provider credentials.

[Cloud Run source deployment](https://docs.cloud.google.com/run/docs/deploying-source-code) · [Cloud Run secrets](https://docs.cloud.google.com/run/docs/configuring/services/secrets)

## Publish to GitHub Pages

1. In **Settings → Secrets and variables → Actions → Variables**, create the repository variable `NEXT_PUBLIC_API_URL` with the HTTPS Render or Cloud Run origin. Set the backend origin only. Keep provider keys in the backend host.
2. In **Settings → Pages**, select **GitHub Actions** as the source. The workflow builds on pushes to `main` affecting the frontend or workflow file. Run **Deploy HealthBot to GitHub Pages** manually after changing the repository variable.
3. Open [the HealthBot Pages project](https://shanu1110.github.io/HealthBot-Patient-Education-Assistant/) once the Pages deployment succeeds. CORS permits `https://shanu1110.github.io` and `http://localhost:3000`. GitHub Pages project paths on the same hostname share an origin.

[GitHub Pages publishing sources](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

## Original learning workflow

The root `main.py` and `HealthBot.ipynb` retain the original interactive lesson, optional knowledge check, A–F answer grading, and related-topic suggestions. Install the root `requirements.txt` into a separate environment and run `python main.py` or `jupyter notebook HealthBot.ipynb`. For the CLI or notebook environment, set `OPENAI_BASE_URL=https://api.openai.com/v1` for a standard OpenAI key, or use the Vocareum base URL for a Vocareum key.
