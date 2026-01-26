from google import genai

client = genai.Client(api_key="AIzaSyA7cHhQvqkAjZXD-lf0tOjQikO5tkEEYgY")
resp = client.models.generate_content(
    model="gemini-2.0-flash",
    contents="Say hello in JSON"
)
print(resp.text)
