import json
import os
import tempfile

import boto3
import faiss

BUCKET = os.environ["S3_BUCKET_NAME"]
REGION = os.getenv("AWS_DEFAULT_REGION", "ap-southeast-2")

s3 = boto3.client("s3", region_name=REGION)


def save_retrieval_data(document_id, index, chunks):
    prefix = f"documents/{document_id}"

    fd, temp_path = tempfile.mkstemp(suffix=".faiss")
    os.close(fd)

    try:
        faiss.write_index(index, temp_path)

        s3.upload_file(
            temp_path,
            BUCKET,
            f"{prefix}/index.faiss"
        )

    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    s3.put_object(
        Bucket=BUCKET,
        Key=f"{prefix}/chunks.json",
        Body=json.dumps(chunks).encode("utf-8"),
        ContentType="application/json"
    )


def load_retrieval_data(document_id):
    prefix = f"documents/{document_id}"

    fd, temp_path = tempfile.mkstemp(suffix=".faiss")
    os.close(fd)

    try:
        s3.download_file(
            BUCKET,
            f"{prefix}/index.faiss",
            temp_path
        )

        index = faiss.read_index(temp_path)

    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    response = s3.get_object(
        Bucket=BUCKET,
        Key=f"{prefix}/chunks.json"
    )

    chunks = json.loads(response["Body"].read())

    return index, chunks