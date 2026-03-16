from transformers import pipeline

summarizer = pipeline("summarization")

text = """
Artificial intelligence is transforming the world by enabling machines
to perform tasks that normally require human intelligence.
"""

result = summarizer(text, max_length=50, min_length=10)

print(result)