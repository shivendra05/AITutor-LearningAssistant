# LearnMate AI deployment guide

This guide covers deploying LearnMate AI to **Streamlit Community Cloud**, a straightforward hosting option for this Streamlit project. It explains how to prepare the GitHub repository, configure the Gemini API key securely, publish the app, verify the live version, and find its public URL.

> Deployment requires access to the GitHub repository, a Streamlit Community Cloud account, and a valid Gemini API key. Do not put an API key in source code, this document, GitHub, or a screenshot.

## 1. What you need

- A GitHub account with access to `shivendra05/AITutor-LearningAssistant`.
- A Streamlit Community Cloud account: <https://share.streamlit.io/>.
- A Gemini API key from Google AI Studio.
- The project source pushed to GitHub.

The app's entry point is `app.py`, dependencies are listed in `requirements.txt`, and the app reads `GEMINI_API_KEY` from the process environment or Streamlit secrets.

Community Cloud must be able to read the source repository. This deployment uses a public GitHub repository; making a private repository public exposes its code, history, and documentation to everyone. If you need private source, use a hosting provider that supports private GitHub repositories instead.

## 2. Prepare and verify the project locally

From the project root, check the project and run its automated tests:

```powershell
git status --short
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"
```

Run the app locally once to verify the configured API key and the main workflow:

```powershell
.\venv\Scripts\python.exe -m streamlit run app.py
```

Verify that Learn, Practice, Quiz, and Progress load. Stop the local server with `Ctrl+C` when done.

Before publishing, check that:

- `requirements.txt` contains the packages needed to run the app.
- `app.py` is at the repository root.
- `.env`, `.streamlit/secrets.toml`, and real API keys are not staged or committed.
- Runtime files in `data/*.json` are not needed as seeded production data; these are excluded from Git.
- The branch you plan to deploy contains the version you have tested.

The repository's `.gitignore` excludes local environment files, Streamlit secrets, and runtime JSON histories. Confirm this is still true before publishing:

```powershell
git check-ignore .env .streamlit/secrets.toml data/quiz_history.json
```

Each path should be reported as ignored. If a secret was ever committed, removing it in a later commit is not enough: revoke/rotate the key with its provider, then remove the secret from Git history as appropriate.

## 3. Push the project to GitHub

If the repository is already on GitHub, commit and push the changes intended for deployment using your usual Git workflow. Review staged files carefully; do not stage `.env` or secrets.

Example commands (replace the commit message as appropriate):

```powershell
git add README.md CAPSTONE_REPORT.md app.py app_pages config core docs modules services tests utils requirements.txt .gitignore .streamlit
git diff --cached --stat
git diff --cached
git commit -m "Prepare LearnMate AI deployment"
git push origin main
```

Use the repository's actual default/deployment branch if it is not `main`. The `git diff --cached` review is important: only push the files you intend to publish. Do not use `git add .` without checking the staged changes.

If you are not allowed to push directly to the deployment branch, push a feature branch and merge it through the repository's normal review process first.

## 4. Create the Community Cloud app

1. Open <https://share.streamlit.io/> and sign in with GitHub.
2. Authorize Streamlit Community Cloud to access the repository if prompted. Grant access only to the repository or organization needed for this project.
3. Choose **Create app** (or the equivalent new-app action in the current dashboard).
4. Select the repository `shivendra05/AITutor-LearningAssistant`.
5. Select the branch containing the tested code (for example, `main`).
6. Set the main file path to:

   ```text
   app.py
   ```

7. If the deployment form offers an advanced Python-version setting, select a version supported by the current Community Cloud runtime and compatible with the project's dependencies. This deployment uses Python 3.14.
8. Open **Advanced settings** or the app's **Settings → Secrets** before or after creating the app, depending on the current dashboard flow.
9. Add the Gemini key as a TOML secret:

   ```toml
   GEMINI_API_KEY = "paste-your-real-key-here"
   ```

   Replace the placeholder with your actual key. Do not include this real value in the repository or this guide.
10. Save the settings and deploy (or restart/reboot the app if it was created before adding the secret).

Community Cloud may take a few minutes to install requirements and start the application. Watch the app's deployment logs for package installation errors, missing secrets, or startup exceptions.

## 5. Find the public URL

After the deployment succeeds:

1. Open the app entry in the Community Cloud dashboard.
2. Use **Open app** (or the displayed app link).
3. Copy the full `https://...streamlit.app` address from the browser.
4. Open that address in a private/incognito window or a different browser to confirm it is publicly reachable without your signed-in dashboard session.
5. Record the exact URL in:
   - `CAPSTONE_REPORT.md` under **Working Prototype** and **Project Demo**.
   - `README.md` in the deployment section.
   - `docs/demo_script.md` where it currently directs the presenter to the deployed app.

The URL is assigned by Community Cloud; it cannot be known or documented accurately until the app has been created successfully. If the dashboard allows changing the app subdomain, set it there and use the final displayed URL.

## 6. Verify the deployed application

Test the public app from a fresh browser session:

- The app opens without an exception.
- Student Profile and shared navigation work.
- Learn accepts a question and displays a response.
- Practice generates a question, accepts an answer, and gives feedback.
- Quiz generates questions, evaluates answers, and displays results.
- Progress loads and displays an informative empty state or recorded activity.
- Missing/invalid Gemini credentials result in a clear configuration error rather than a traceback.
- The Community Cloud logs do not show recurring startup or runtime errors.

The repository's automated tests mock Gemini and are run locally; a passing test suite does not replace checking a live Gemini request on the deployed app.

If you change the selected deployment branch, Community Cloud normally redeploys when new commits are pushed to that branch. Check the dashboard and logs after each deployment, then repeat the key public-app checks above.

## 7. Data persistence and privacy limitations

The application currently stores learning histories in local JSON files under `data/`. These are appropriate for local development and a prototype, but Community Cloud's local filesystem should not be treated as durable storage: files may be lost when the app is rebuilt, restarted, or moved to another instance. Local files also do not provide robust isolation for multiple students sharing one deployed app.

For a real multi-user or long-running deployment, replace local JSON persistence with a hosted database and define authentication and per-student access controls before storing personal learning records. Do not put student or family information into public reports, logs, or test data.

## 8. Troubleshooting

### App reports that AI credentials are missing

- In Community Cloud, open the app's **Settings → Secrets**.
- Confirm the secret is valid TOML and the key is named exactly `GEMINI_API_KEY`.
- Save the secret, then restart/reboot the app.
- Do not add the key to `requirements.txt`, Python files, GitHub Actions logs, or a committed `.env`.

### Dependency installation fails

- Read the first package error in the Community Cloud logs.
- Confirm the package is listed in `requirements.txt` with a version compatible with the selected Python runtime.
- Reproduce locally in the project's environment, update the dependency declaration only when needed, test, then push the fix.

### App fails during startup

- Confirm the branch and main file path are correct (`app.py`).
- Check the logs for the first traceback and fix that underlying error.
- Verify that application startup does not depend on untracked local files or a local `.env`.
- Confirm any required secret is configured in the Cloud dashboard.

### Deployment succeeds but a feature fails

- Reproduce the issue using the public URL and note the page, action, and visible error.
- Check the Community Cloud app logs at the same time.
- Test the affected flow locally with the same configuration where possible.
- Fix, run the automated tests, push the change, and verify the new deployment.

### App opens but progress disappears

This is a known limitation of local JSON storage in a hosted environment, not evidence that the deployment itself failed. Use a hosted database if progress must persist reliably across restarts or between users.

## Deployment completion record

- **Hosting platform:** Streamlit Community Cloud
- **GitHub repository:** `shivendra05/AITutor-LearningAssistant` (public)
- **Deployment branch:** `main`
- **Main file:** `app.py`
- **Public URL:** <https://aitutor-learningassistant-fbltjsk6dhkgywddstq7tz.streamlit.app/>
- **Deployment date:** 2026-12-20
- **Public smoke test completed:** Yes, 2026-12-20
- **Learn / Practice / Quiz / Progress checked:** Yes; live Learn, Practice question generation, Quiz question generation, and Progress page were verified.
- **Live Gemini request checked:** Yes; generated a tutor explanation, a Practice question, and Quiz questions.
- **Known limitation:** Runtime JSON history is not durable hosted storage.
