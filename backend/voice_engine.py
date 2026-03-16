import speech_recognition as sr
import pyttsx3

def speak(text):

    print("Assistant:", text)

    try:
        engine = pyttsx3.init()

        voices = engine.getProperty('voices')
        engine.setProperty('voice', voices[0].id)
        engine.setProperty('rate', 165)

        engine.say(text)
        engine.runAndWait()

        engine.stop()

    except Exception as e:
        print("Speech error:", e)


def listen():

    r = sr.Recognizer()

    with sr.Microphone() as source:

        print("Listening...")

        r.adjust_for_ambient_noise(source, duration=0.5)

        audio = r.listen(source, timeout=5, phrase_time_limit=6)

    try:

        text = r.recognize_google(audio)

        print("You said:", text)

        return text.lower()

    except sr.UnknownValueError:
        return "none"

    except Exception as e:

        print("Voice error:", e)

        return "none"