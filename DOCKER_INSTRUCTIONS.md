# Docker Setup For Voice Assistant Project

## 1) Confirmed Configuration

The project already satisfies the required Docker prompt:

- Base image: python:3.9
- Working directory: /app
- Copies project files into container
- Installs dependencies from requirements.txt
- Exposes port 8501
- Runs app with: streamlit run app.py

## 2) Files Used

- Dockerfile
- requirements.txt
- app.py (root entrypoint that launches frontend/app.py)

## 3) Build Image

Run this from the project root folder:

docker build -t voice-assistant .

## 4) Run Container

docker run -p 8501:8501 voice-assistant

Then open:

http://localhost:8501

## 5) Stop Container

Press Ctrl + C in the terminal where the container is running.

## 6) Optional: Run In Detached Mode

docker run -d --name voice-assistant-app -p 8501:8501 voice-assistant

To stop detached container:

docker stop voice-assistant-app

## 7) Optional: Rebuild After Code Changes

If you changed Python files or requirements, rebuild:

docker build --no-cache -t voice-assistant .
