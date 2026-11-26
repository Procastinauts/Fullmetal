from nltk.corpus import stopwords
from sentence_transformers import SentenceTransformer
from sklearn.linear_model import LassoCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, r2_score
from pathlib import Path
from tqdm.auto import tqdm
import pickle
import re
import numpy as np
import pandas as pd 
MAIN_DIR = Path(__file__).resolve().parent
MODEL_DIR= MAIN_DIR.parent / "model_stash"

stop_words = set(stopwords.words('english')) 

model = SentenceTransformer(
    "static-retrieval-mrl-en-v1",
    cache_folder="../local model",  # Path to your local directory
)

# model = SentenceTransformer(
#     "nomic-ai/nomic-embed-text-v1",
#     cache_folder="../local model",  # Path to your local directory
# )


def olddognewtricks(filtered_features,X_features, y_feature,old_df, new_df, reg_model):
    old_df = pd.read_csv(old_df)[filtered_features]
    new_df = pd.read_csv(new_df)[filtered_features]
    df = pd.concat([old_df, new_df])
    if "Description" in filtered_features:
        df = df.drop_duplicates(subset=['Description'])
    df = df.dropna(subset=[y_feature]) 
    if X_features == 'Embeddings':
        embeddings = []
        for i in tqdm(
            df.itertuples(), total=len(df), desc='Generating Embeddings'
        ):
            embs = preprocess(i.Description)
            embs = model.encode(embs)
            embeddings.append(embs)
        df['Embeddings'] = embeddings
        X = np.vstack(df['Embeddings'].values)
    else:
        X = df[X_features]
        
    y = df[y_feature]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )
    
    try: 
        piper = pickle.loads(Path("piper.pkl").read_bytes())
    except FileNotFoundError:
        piper = make_pipeline(StandardScaler(), reg_model)
        
    # Fixed: pass y_train instead of X_test
    piper.fit(X_train, y_train)
    y_pred = piper.predict(X_test)
    
    # Fixed: y_test goes first, y_pred goes second
    mae = mean_absolute_error(y_test, y_pred)
    r2 = r2_score(y_test, y_pred)
    
    specs = f"MAE of {mae:.2f} and R^2 Value of {r2:.2f}"
    Path("piper.pkl").write_bytes(pickle.dumps(piper, protocol=pickle.HIGHEST_PROTOCOL))
    return specs

def preprocess(text: str) -> str:
    text  = text.lower()
    text  = re.sub(r'[^a-zA-Z\s]', '', text)
    words = [w for w in text.split() if w not in stop_words and len(w) > 1]
    return " ".join(words)
