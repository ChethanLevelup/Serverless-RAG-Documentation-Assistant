
import sys
import os
import uuid
from pathlib import Path
from io import BytesIO

import boto3
from dotenv import load_dotenv
from flask import Flask, request, jsonify, send_from_directory
from werkzeug.utils import secure_filename

# Project root
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

# Load environment variables
load_dotenv(ROOT_DIR / ".env")

# Import existing RAG functions
from backend.rag import (
    extract_text,
    create_chunks,
    create_vector_store,
    retrieve_chunks,
    generate_answer,
)

# Flask application
app = Flask(__name__, static_folder="static", static_url_path="")

# AWS configuration
BUCKET_NAME = os.getenv("S3_BUCKET_NAME")
AWS_REGION = os.getenv("AWS_DEFAULT_REGION", "ap-southeast-2")

s3 = boto3.client("s3", region_name=AWS_REGION)

# In-memory session store
state = {
    "chunks": None,
    "index": None,
    "doc_name": None,
    "page_count": 0,
    "s3_key": None
}


# Serve frontend
@app.route("/")
def index():
    return send_from_directory("static", "index.html")


# Upload and process PDF

@app.route("/upload", methods=["POST"])
def upload():
    file = request.files.get("file")

    if not file or not file.filename.lower().endswith(".pdf"):
        return jsonify({"error": "Please upload a valid PDF file."}), 400

    if not BUCKET_NAME:
        return jsonify({"error": "S3 bucket name is missing in .env"}), 500

    try:
        pdf_bytes = file.read()

        if not pdf_bytes:
            return jsonify({"error": "The uploaded PDF is empty."}), 400

        filename = secure_filename(file.filename)

        # 1. Process the PDF before uploading it to S3
        pages = extract_text(BytesIO(pdf_bytes))

        if not pages:
            return jsonify({
                "error": "No readable text found in the PDF."
            }), 422

        chunks = create_chunks(pages)

        if not chunks:
            return jsonify({
                "error": "No text chunks could be generated."
            }), 422

        index = create_vector_store(chunks)

        # 2. Upload the successfully processed PDF to S3
        s3_key = f"documents/{uuid.uuid4().hex}_{filename}"

        s3.put_object(
            Bucket=BUCKET_NAME,
            Key=s3_key,
            Body=pdf_bytes,
            ContentType="application/pdf"
        )

        # 3. Remember the previous document's S3 key
        old_s3_key = state["s3_key"]

        # 4. Update the application with the new document
        state["chunks"] = chunks
        state["index"] = index
        state["doc_name"] = filename
        state["page_count"] = len(pages)
        state["s3_key"] = s3_key

        print("New PDF uploaded to S3:", s3_key)

        # 5. Delete the previous PDF, if one existed
        cleanup_warning = None

        if old_s3_key:
            try:
                s3.delete_object(
                    Bucket=BUCKET_NAME,
                    Key=old_s3_key
                )
                print("Previous PDF deleted:", old_s3_key)

            except Exception as e:
                print("Previous PDF cleanup failed:", str(e))
                cleanup_warning = (
                    "New document is active, but the previous PDF "
                    "could not be deleted from S3."
                )

        response_data = {
            "message": "Document uploaded and processed successfully!",
            "doc_name": filename,
            "page_count": len(pages),
            "chunk_count": len(chunks)
        }

        if cleanup_warning:
            response_data["warning"] = cleanup_warning

        return jsonify(response_data)

    except Exception as e:
        print("Upload error:", str(e))
        return jsonify({
            "error": f"Processing failed: {str(e)}"
        }), 500



# Ask a question
@app.route("/ask", methods=["POST"])
def ask():

    if state["chunks"] is None or state["index"] is None:
        return jsonify({
            "error": "No document has been uploaded yet."
        }), 400

    data = request.get_json(silent=True) or {}
    question = data.get("question", "").strip()

    if not question:
        return jsonify({
            "error": "Please provide a question."
        }), 400

    try:
        results = retrieve_chunks(
            question,
            state["chunks"],
            state["index"],
            top_k=3
        )

        answer = generate_answer(question, results)

        return jsonify({
            "answer": answer,
            "sources": results
        })

    except Exception as e:
        print("Question error:", str(e))
        return jsonify({
            "error": f"Failed to generate answer: {str(e)}"
        }), 500


# Clear current document
@app.route("/clear", methods=["POST"])
def clear():
    try:
        # Delete the PDF from S3 if one is uploaded
        if state["s3_key"]:
            s3.delete_object(
                Bucket=BUCKET_NAME,
                Key=state["s3_key"]
            )
            print("Deleted PDF from S3:", state["s3_key"])

        # Clear the application memory
        state["chunks"] = None
        state["index"] = None
        state["doc_name"] = None
        state["page_count"] = 0
        state["s3_key"] = None

        return jsonify({
            "message": "Document cleared and deleted from S3 successfully."
        })

    except Exception as e:
        print("Clear error:", str(e))
        return jsonify({
            "error": f"Failed to clear document: {str(e)}"
        }), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)
