# Voice Assistant Demo Flow (Instructor)

## Goal
Show a stable end-to-end voice assistant with multilingual command understanding and mandatory voice PIN verification before sensitive actions.

## Demo Duration
12 to 15 minutes.

## Setup Checklist (2 minutes)
1. Activate environment and run backend API.
2. Confirm microphone access is allowed.
3. Confirm Telegram bot token/chat ID are configured (if Telegram demo is included).
4. Ensure a user account exists with a 4-digit voice PIN.

## Demo Sequence
1. Basic reliability check:
- Say wake phrase and ask time.
- Expected: assistant responds consistently, no crash.

2. End-to-end voice flow (non-sensitive):
- Trigger a read-only action like list contacts.
- Expected: action completes through voice prompts.

3. Multilingual command handling:
- Use Hindi-transliterated command like "telegram bhejo".
- Expected: command is recognized and flow continues.

4. Sensitive action with PIN gate:
- Run secure email or Telegram send flow.
- Expected: assistant asks for PIN verification before execution.
- Provide wrong PIN once, then correct PIN.
- Expected: wrong PIN rejected, correct PIN executes action.

5. Failure handling proof:
- Simulate a messaging failure (invalid chat ID or unavailable channel).
- Expected: assistant gives graceful failure message and does not crash.

## Evaluation Points to Call Out
- Voice flow now supports multi-step completion without dropping to text mode.
- Sensitive actions are blocked until voice PIN verification succeeds.
- Multilingual inputs improve accessibility while retaining existing English commands.
- Failures are handled with user-facing guidance and logging.

## Backup Plan
If microphone/network is unstable, run scripted smoke flow:
- `c:/Users/ujwal/OneDrive/Desktop/voice_assistant_project/.venv/Scripts/python.exe backend/smoke_voice_flow.py`
- Show all PASS results as deterministic validation evidence.
