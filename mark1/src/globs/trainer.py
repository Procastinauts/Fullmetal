from nltk.corpus import stopwords
from sentence_transformers import SentenceTransformer
from sklearn.linear_model import LassoCV,LinearRegression,LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, r2_score
from pathlib import Path
from tqdm.auto import tqdm
import pickle
import re
import os
import numpy as np
import pandas as pd
import sqlite3 

MAIN_DIR= Path(__file__).resolve().parent.parent
MODEL_STASH = MAIN_DIR/"model_stash"

model_dict={"category":("cat_scaler.pkl",LassoCV(cv=5, random_state=42,max_iter=10000),["TaskType","Description"],"Embeddings","TaskType"),
            "difficulty":("difficulty.pkl",LassoCV(cv=5, random_state=42,max_iter=10000),["Difficulty","Description"],"Embeddings","Difficulty"),
            "procrastination":("model.pkl",LinearRegression()),
            "completion":("cancomplete.pkl",LogisticRegression(max_iter=1000)),
            "bettercompletion":("betcomplete.pkl",RandomForestClassifier(n_estimators=100, class_weight='balanced', random_state=42))
            }

def search(index,old_df,new_df,embedding_model):
    model_file, reg_model,filtered_features,X_features,y_feature = model_dict.get(index)
    old_df = pd.read_csv(old_df)[filtered_features]
    if new_df:
        new_df = pd.read_csv(new_df)[filtered_features]
        df = pd.concat([old_df, new_df])
    else:
        df=old_df
    if "Description" in filtered_features:
        df = df.drop_duplicates(subset=['Description'])
    df = df.dropna(subset=[y_feature])
    feedback = olddognewtricks(df=df,model_file=MODEL_STASH/model_file ,reg_model=reg_model,
                    X_features=X_features,y_feature=y_feature,embedding_model=embedding_model)
    return feedback

def olddognewtricks(df,model_file,embedding_model,X_features, y_feature, reg_model):
    
    if X_features == 'Embeddings':
        embeddings = []
        for i in tqdm(
            df.itertuples(), total=len(df), desc='Generating Embeddings'
        ):
            embs = embedding_model.encode(i.Description)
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
        piper = pickle.loads(Path(model_file).read_bytes())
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

#def calculating_procrastinationrisk(df):
    df = df.copy()
    if "ProcrastinationRisk" in df.columns:
        return df
    def min_max_scale(series):
        denominator = series.max() - series.min()
        return (series - series.min()) / denominator if denominator != 0 else series - series.min()
    weekly_sm = df["social_media_hours"].rolling(window=7, min_periods=1).mean()
    weekly_sm_scaled = min_max_scale(weekly_sm)