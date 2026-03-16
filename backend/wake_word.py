from voice_engine import listen, speak

def wait_for_wake_word():

    speak("Say hello assistant to start")

    while True:

        command = listen()

        if command == "none":
            continue

        if "hello assistant" in command or "assistant" in command:

            speak("Yes, how can I help you")

            return