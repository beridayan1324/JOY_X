from google import genai
import os

# 1. Configure your API key
API_KEY = "AIzaSyBWtjDW4tu0cwV1FWquuC0dmzz_YdCNRNw"
# The client can pick it up from the environment or you can pass it directly
os.environ["GOOGLE_API_KEY"] = API_KEY

# 2. Create a client instance
client = genai.Client(api_key=API_KEY)

print("--- Testing Connection ---")
try:
    # 3. Send a test message to a specific model
    # Note: Using gemini-2.0-flash as a standard test model
    response = client.models.generate_content(
        model="gemini-2.5-flash", 
        contents="Hello! Are you working?"
    )
    
    print(f"Model Response: {response.text}")
    print("-" * 30)

    # 4. Optional: List available models again to verify access
    print("--- Available Gemini Models ---")
    for model in client.models.list():
        print(f"Name: {model.name} ({model.display_name})")

except Exception as e:
    print(f"Error: {e}")