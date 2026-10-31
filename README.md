# 🏋️ RepSense — AI Powered Gym Trainer

Real-time exercise tracking in the browser: MediaPipe pose detection counts your reps and checks your form, and a Groq LLM + gTTS voice coach gives spoken cues.

Supported exercises: Squats, Push-ups, Biceps Curls, Shoulder Press, Lunges.

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

Create a `.env` file (git-ignored) with your key from https://console.groq.com/keys:

```
GROQ_API_KEY=your-key
```

Then run `streamlit run main.py`. Voice coaching is optional; without a key the app still tracks reps.

## Run tests

```bash
pip install pytest
python -m pytest
```

## Deploy on Streamlit Community Cloud

1. Push this repo to GitHub.
2. On https://share.streamlit.io, click **Create app**, choose the repo, branch `main`, and main file `main.py`.
3. Open **Advanced settings**:
   - **Python version:** 3.12 (3.11 to 3.13 all work).
   - **Secrets:** paste the contents of `.streamlit/secrets.toml.example`, filled in. At minimum set `GROQ_API_KEY`.
4. Deploy.

### Camera not connecting on the deployed app?

WebRTC needs a **TURN server** to get through most firewalls and NATs, and Streamlit Cloud's network usually requires one. Add one credential pair to your app's Secrets and streamlit-webrtc will use it automatically:

- Cloudflare (free tier): `CLOUDFLARE_TURN_KEY_ID` and `CLOUDFLARE_TURN_KEY_API_TOKEN`
- or Twilio: `TWILIO_ACCOUNT_SID` and `TWILIO_AUTH_TOKEN`

### Notes

- Keep `requirements.txt`, `packages.txt` and all `.py` files saved as **UTF-8**. In Windows PowerShell 5.1, `echo ... > file` writes UTF-16, which breaks both pip and Python imports. `tests/test_project_files.py` checks for this.
- Streamlit Cloud's disk is temporary, so the SQLite workout history (`data.db`) resets when the app restarts or redeploys.
