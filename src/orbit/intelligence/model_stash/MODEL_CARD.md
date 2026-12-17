# Bundled schema-2 demonstration models

Generated on 17 December 2026 with Python 3.12, scikit-learn 1.8.0, NumPy 2.3.5, pandas 2.2.3, sentence-transformers 6.3.0 and the actual `sentence-transformers/static-retrieval-mrl-en-v1` embedding model.

- `tasktype.pkl`: full StandardScaler + LogisticRegression pipeline, string class labels.
- `difficulty.pkl`: full StandardScaler + LassoCV pipeline, 1–10 output used with validation/clipping.
- `procrastination.pkl`: `intelligence.predictors.delay.ProcrastinationModel`, RidgeCV + categorical/numeric pipeline; optional project adjustment remains untrained until project observations exist.

Each active artifact contains `{schema: 2, sklearn: '1.8.0', model: ...}`. All are trained from the restored bundled sample; no browser test observation or private user record is included. The embedding weights are downloaded once during setup, saved outside this folder, and subsequently loaded with local-files-only. Training/prediction use the same model identity.

Evaluation: type accuracy 0.6714, difficulty R² 0.1011 / MAE 1.9564, delay participant-group CV R² 0.0387. Text scores use a fixed 80/20 split of 347 distinct descriptions; final deployed pipelines fit all 347. Delay uses 930 rows. These weak, internal demonstration-data results do not establish effectiveness. See the sample-data provenance and root VALIDATION.md.

`legacy/` preserves the original bare estimators/scalers. They are not loaded by the current app and fail the schema-2 check. Do not copy them over the active models. Import paths of the delay class must remain stable. Only load trusted pickle files.
