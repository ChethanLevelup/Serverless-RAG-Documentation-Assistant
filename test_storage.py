
import os
import uuid

import boto3
import faiss
import numpy as np
from dotenv import load_dotenv

load_dotenv()

from backend.storage import save_retrieval_data, load_retrieval_data

bucket = os.environ["S3_BUCKET_NAME"]
document_id = "storage-test-" + str(uuid.uuid4())

# Create a tiny sample FAISS index
index = faiss.IndexFlatIP(3)
vectors = np.array([[1, 0, 0], [0, 1, 0]], dtype="float32")
index.add(vectors)

chunks = [
    {"text": "Test document one", "page": 1},
    {"text": "Test document two", "page": 2},
]

try:
    save_retrieval_data(document_id, index, chunks)

    loaded_index, loaded_chunks = load_retrieval_data(document_id)

    print("Original vectors:", index.ntotal)
    print("Loaded vectors:", loaded_index.ntotal)
    print("Chunks recovered:", loaded_chunks)

    assert loaded_index.ntotal == 2
    assert loaded_chunks == chunks

    print("S3 persistence test PASSED")

finally:
    s3 = boto3.client(
        "s3",
        region_name=os.getenv("AWS_DEFAULT_REGION", "ap-southeast-2")
    )

    prefix = f"documents/{document_id}/"
    result = s3.list_objects_v2(Bucket=bucket, Prefix=prefix)

    if "Contents" in result:
        s3.delete_objects(
            Bucket=bucket,
            Delete={
                "Objects": [{"Key": obj["Key"]} for obj in result["Contents"]]
            }
        )
