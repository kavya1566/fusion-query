from sentence_transformers import SentenceTransformer
from transformers import logging

logging.set_verbosity_error()

model = SentenceTransformer("all-MiniLM-L6-v2")

def generate_embeddings(chunks):
    embeddings = model.encode(chunks, convert_to_tensor = False)
    return embeddings

def embed_query(query):
    return model.encode(query)