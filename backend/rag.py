
import os
import faiss
import numpy as np

from pypdf import PdfReader
from sentence_transformers import SentenceTransformer
from google import genai
from dotenv import load_dotenv

load_dotenv()

# 1. Load embedding model
embedding_model = SentenceTransformer("all-MiniLM-L6-v2")

# 2. Initialize Gemini
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# 3. Extract text from PDF
def extract_text(pdf_file):

    reader = PdfReader(pdf_file)
    pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text()

        if text:
            pages.append({
                "text": text,
                "page": page_number
            })

    return pages

# 4. Split text into chunks
def create_chunks(pages, chunk_size=500, overlap=100):

    chunks = []

    for page in pages:
        text = page["text"]

        start = 0

        while start < len(text):
            end = start + chunk_size

            chunk = text[start:end]

            if chunk.strip():
                chunks.append({
                    "text": chunk,
                    "page": page["page"]
                })

            start += chunk_size - overlap

    return chunks

# 5. Generate embeddings and build FAISS index
def create_vector_store(chunks):

    texts = [chunk["text"] for chunk in chunks]

    embeddings = embedding_model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True
    )

    embeddings = np.asarray(embeddings, dtype="float32")

    dimension = embeddings.shape[1]

    index = faiss.IndexFlatIP(dimension)

    index.add(embeddings)

    return index

# 6. Retrieve relevant chunks
def retrieve_chunks(question, chunks, index, top_k=3):

    query_embedding = embedding_model.encode(
        [question],
        convert_to_numpy=True,
        normalize_embeddings=True
    )

    query_embedding = np.asarray(
        query_embedding,
        dtype="float32"
    )

    scores, indices = index.search(
        query_embedding,
        min(top_k, len(chunks))
    )

    results = []

    for idx, score in zip(indices[0], scores[0]):

        if idx >= 0:
            results.append({
                "text": chunks[idx]["text"],
                "page": chunks[idx]["page"],
                "score": float(score)
            })

    return results

# 7. Generate answer using Gemini

def generate_answer(question, retrieved_chunks):

    context = ""

    for item in retrieved_chunks:
        context += (
            f"\nPage {item['page']}:\n"
            f"{item['text']}\n"
        )

    prompt = f"""
    You are an intelligent AI document assistant.

    Your task is to answer the user's question.

    DOCUMENT CONTEXT:
    {context}

    USER QUESTION:
    {question}

    INSTRUCTIONS:

    1. First, determine whether the document context
       contains enough information to answer the question.

    2. If the answer is available in the document,
       answer using the document information.

    3. If the answer is not available in the document,
       use your general knowledge to answer the question.

    4. When using general knowledge, explicitly mention:
       "This information is based on general knowledge,
       not directly from the uploaded document."

    5. Never invent document citations or claim that
       general knowledge came from the document.

    6. Give clear, accurate and understandable answers.

    ANSWER:
    """

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt
    )

    return response.text
