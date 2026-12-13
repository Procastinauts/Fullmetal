from sentence_transformers import SentenceTransformer


# model = SentenceTransformer(
#     "nomic-ai/nomic-embed-text-v1", trust_remote_code=True
# )
model = SentenceTransformer(
    "all-MiniLM-L6-v2", trust_remote_code=True
)
model.save("./local_model")
print("Choose a model first")
