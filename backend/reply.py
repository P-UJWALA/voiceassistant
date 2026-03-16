import os
from dotenv import load_dotenv
from huggingface_hub import InferenceClient

load_dotenv()

api_key = os.getenv("HUGGINGFACE_API_KEY")
client = InferenceClient(api_key=api_key)

def generate_reply(email_text):
    prompt = f"""
    Write a short professional email reply for the following email:

    {email_text}

    Keep it polite and concise.
    """

    result = client.text_generation(
        prompt,
        model="mistralai/Mistral-7B-Instruct-v0.2",
        max_new_tokens=150
    )

    return result