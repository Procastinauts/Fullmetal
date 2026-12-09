"""Explicit baseline for integration; does not load the legacy embedding pickles."""
import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression, Ridge

class TextModels:
    def fit(self, data):
        data = data.dropna(subset=['Description','TaskType','Difficulty']).drop_duplicates('Description')
        self.category = make_pipeline(TfidfVectorizer(ngram_range=(1,2)), LogisticRegression(max_iter=1000))
        self.difficulty = make_pipeline(TfidfVectorizer(ngram_range=(1,2)), Ridge(alpha=10))
        self.category.fit(data.Description, data.TaskType)
        self.difficulty.fit(data.Description, data.Difficulty)
        return self

    def predict(self, description):
        return str(self.category.predict([description])[0]), int(np.clip(np.rint(self.difficulty.predict([description])[0]),1,10))
