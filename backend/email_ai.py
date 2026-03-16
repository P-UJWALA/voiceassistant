from transformers import pipeline

# load model once
summarizer = pipeline(
    task="summarization",
    model="facebook/bart-large-cnn"
)

def summarize_email(text):

    if text is None or len(text) < 80:
        return text

    # shorten very long emails
    text = text[:1000]

    result = summarizer(
        text,
        max_length=80,
        min_length=20,
        do_sample=False
    )

    return result[0]["summary_text"]