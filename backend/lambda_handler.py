
import os
import json
import uuid
import base64
import boto3
from io import BytesIO

from backend.rag import (
    extract_text,
    create_chunks,
    create_vector_store,
    retrieve_chunks,
    generate_answer
)
from backend.storage import save_retrieval_data, load_retrieval_data

BUCKET = os.environ["S3_BUCKET_NAME"]
REGION = os.getenv("AWS_DEFAULT_REGION", "ap-southeast-2")

s3 = boto3.client("s3", region_name=REGION)


def response(status, data):
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*"
        },
        "body": json.dumps(data)
    }


def handler(event, context):
    try:
        method = event.get("requestContext", {}).get("http", {}).get("method", "")
        path = event.get("rawPath", "")

        body = event.get("body") or "{}"

        if event.get("isBase64Encoded"):
            body = base64.b64decode(body).decode("utf-8")

        data = json.loads(body)

        # UPLOAD
        if method == "POST" and path.endswith("/upload"):
            pdf_bytes = base64.b64decode(data["pdf_base64"])
            filename = data.get("filename", "document.pdf")

            pages = extract_text(BytesIO(pdf_bytes))

            if not pages:
                return response(422, {"error": "No readable PDF text found"})

            chunks = create_chunks(pages)

            if not chunks:
                return response(422, {"error": "No text chunks generated"})

            index = create_vector_store(chunks)
            document_id = str(uuid.uuid4())

            prefix = f"documents/{document_id}"

            s3.put_object(
                Bucket=BUCKET,
                Key=f"{prefix}/original.pdf",
                Body=pdf_bytes,
                ContentType="application/pdf"
            )

            save_retrieval_data(document_id, index, chunks)

            return response(200, {
                "document_id": document_id,
                "filename": filename,
                "page_count": len(pages),
                "chunk_count": len(chunks)
            })

        # ASK
        if method == "POST" and path.endswith("/ask"):
            document_id = data.get("document_id")
            question = data.get("question", "").strip()

            if not document_id or not question:
                return response(400, {
                    "error": "document_id and question are required"
                })

            index, chunks = load_retrieval_data(document_id)

            retrieved = retrieve_chunks(question, chunks, index, top_k=3)
            answer = generate_answer(question, retrieved)

            return response(200, {
                "answer": answer,
                "sources": retrieved
            })

        # CLEAR
        if method == "POST" and path.endswith("/clear"):
            document_id = data.get("document_id")

            if not document_id:
                return response(400, {"error": "document_id is required"})

            prefix = f"documents/{document_id}/"

            result = s3.list_objects_v2(
                Bucket=BUCKET,
                Prefix=prefix
            )

            objects = result.get("Contents", [])

            if objects:
                s3.delete_objects(
                    Bucket=BUCKET,
                    Delete={
                        "Objects": [
                            {"Key": obj["Key"]} for obj in objects
                        ]
                    }
                )

            return response(200, {"message": "Document deleted"})

        return response(404, {"error": "Route not found"})

    except Exception as exc:
        print("Lambda error:", str(exc))
        return response(500, {"error": "Internal server error"})
