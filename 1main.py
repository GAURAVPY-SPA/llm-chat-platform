
from openai import OpenAI, RateLimitError, AuthenticationError, APIConnectionError
from dotenv import load_dotenv
import os
import sys

# Load environment variables
load_dotenv()

# Initialize OpenAI client
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY")
)

# LLM API call
try:
    response = client.responses.create(
        model="gpt-4.1",
        input="What is Python? Explain in simple words."
    )
except RateLimitError as e:
    if "credits" in str(e).lower() or "quota" in str(e).lower():
        sys.exit("No API credits left. Add credits at https://platform.openai.com/settings/organization/billing/")
    sys.exit("Rate limit hit. Wait a moment and try again.")
except AuthenticationError:
    sys.exit("Invalid API key. Check OPENAI_API_KEY in your .env file.")
except APIConnectionError:
    sys.exit("Could not reach the OpenAI API. Check your internet connection.")

# Display AI response
print(response.output_text)
