
import os
import boto3
from dotenv import load_dotenv

# Load credentials from .env
load_dotenv()

# Read configuration
bucket_name = os.getenv("S3_BUCKET_NAME")
region = os.getenv("AWS_DEFAULT_REGION")

# Connect to S3
s3 = boto3.client("s3", region_name=region)

try:
    # Check whether the bucket is accessible
    s3.head_bucket(Bucket=bucket_name)

    print("Successfully connected to AWS S3!")
    print("Bucket:", bucket_name)
    print("Region:", region)

    # Upload a small test file
    s3.put_object(
        Bucket=bucket_name,
        Key="test/connection.txt",
        Body="Hello! DocuMind AI is connected to AWS S3."
    )

    print("Test file uploaded successfully!")

except Exception as e:
    print("S3 connection failed:")
    print(e)
