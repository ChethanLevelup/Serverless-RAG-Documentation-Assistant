

FROM public.ecr.aws/lambda/python:3.11

ENV HF_HOME=/opt/huggingface

COPY requirements.txt ${LAMBDA_TASK_ROOT}/

RUN pip install --upgrade pip && \
    pip install --no-cache-dir --only-binary=:all: -r requirements.txt

COPY backend/ ${LAMBDA_TASK_ROOT}/backend/

# Download and cache the embedding model during image build
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

CMD ["backend.lambda_handler.handler"]
