from sentence_transformers import SentenceTransformer
from pathlib import Path
from globs.trainer import search
from predictors.procrastinate import run
import os

##ALL SPAGHETTI CODE JUST FOR ME TO IDEAIZE THE STRUCTURE

# MAIN_DIR = Path(__file__).resolve().parent.parent
# MODEL_DIR = MAIN_DIR / "local_model"
# DATASETS= MAIN_DIR / "dataset_sample"

# days = {"fri": 1, "mon": 2, "sat": 3, "sun": 4,"thu":5,"tue":6,"wed":7}
# life_event={"project":1,"holiday":2,"normal":3}
# qas = {
#     f"{i+1}":f"{DATASETS}/{fil}"
#  for i,fil in enumerate(f for f in os.listdir(DATASETS) if f.endswith(".json"))}

# # model = SentenceTransformer(
# #     "static-retrieval-mrl-en-v1",
# #     cache_folder=MODEL_DIR,  # Path to your local directory
# # )

# embedding_model = SentenceTransformer(
#     "nomic-ai/nomic-embed-text-v1",
#     cache_folder=MODEL_DIR,  # Path to your local directory
# )
# run(embedder=embedding_model,desc=desc,day=day,sleep=sleep,urg=urg,status=status,est=est).item()
# # run(embedder=embedding_model,)
# # search(embedding_model=embedding_model,)


# for i, fil in enumerate(f for f in os.listdir(DATASETS) if f.endswith(".csv")):
#         (print(f"{i+1}. {fil}"))
#     while True:
#         choice = input("Select the file number: ").strip()
#         if choice in qas:
#             file = qas[choice]
#             break 
#         print("Invalid selection.")
# if __name__ == "__main__":
#     main()