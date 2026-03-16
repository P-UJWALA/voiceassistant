# Voice Assistant Project

Cloud-ready setup for a Streamlit frontend with a Python backend.

## Project Structure

Required deployment files are present:

- app.py
- requirements.txt
- Dockerfile
- README.md

Core folders:

- frontend/: Streamlit UI
- backend/: FastAPI services and assistant logic

## Run Locally

1. Start backend API:

   cd backend
   uvicorn main:app --host 0.0.0.0 --port 8000

2. In another terminal, start Streamlit frontend:

   streamlit run app.py

3. Open:

   http://localhost:8501

## Docker Run

Build image:

docker build -t voice-assistant .

Run container:

docker run -p 8501:8501 -e API_URL=http://host.docker.internal:8000 voice-assistant

Then open:

http://localhost:8501

Note: backend should be running on host port 8000 if you use host.docker.internal.

## requirements.txt Optimization

requirements.txt is intentionally minimal for the Streamlit entrypoint:

- streamlit
- requests
- pandas

This keeps cloud startup faster and avoids unnecessary dependency conflicts.

## Environment Configuration

Secrets and keys must come from environment variables.

Used environment variables:

Frontend:
- API_URL: backend base URL (default: http://127.0.0.1:8000)

Backend:
- JWT_SECRET_KEY: JWT signing secret
- TELEGRAM_BOT_TOKEN
- TELEGRAM_CHAT_ID
- VOICE_PIN
- HUGGINGFACE_API_KEY

Security notes:
- Do not commit .env, credentials.json, or token.pickle.
- A sanitized template is available at backend/.env.example.

## Deploy To Streamlit Cloud

Use this option for the Streamlit frontend app.

1. Push project to GitHub.
2. In Streamlit Cloud, create a new app from the repo.
3. Set Main file path to app.py.
4. In App settings, add secrets/environment:
   - API_URL pointing to your deployed backend endpoint.
5. Deploy.

Important:
- Streamlit Cloud runs the frontend only.
- Backend must be deployed separately and reachable over HTTPS.

## Deploy To Hugging Face Spaces

Use Space SDK: Streamlit.

1. Create a new Space (SDK: Streamlit).
2. Upload/push these files at minimum:
   - app.py
   - requirements.txt
   - frontend/ folder
3. Add Space Variables/Secrets:
   - API_URL (pointing to deployed backend)
4. Start the Space.

Important:
- For full functionality, host backend separately and use its public URL in API_URL.

## Cloud Readiness Status

- Required files: complete
- Streamlit run command: streamlit run app.py
- Dockerized frontend: complete
- Hardcoded backend JWT secret: removed
- Deployment documentation: complete
