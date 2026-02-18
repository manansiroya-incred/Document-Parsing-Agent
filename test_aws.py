import boto3
import os
from dotenv import load_dotenv

load_dotenv()

# Try explicitly setting to us-east-1 first to see if it's a regional subscription issue
client = boto3.client(
    'textract',
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
    region_name="us-east-1" # Force this for the test
)

try:
    # A simple list call to check subscription status
    client.list_adapters()
    print("SUCCESS: Textract is active in us-east-1!")
except Exception as e:
    print(f"FAILED in us-east-1: {e}")