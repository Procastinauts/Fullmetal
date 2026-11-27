import pickle
import numpy as np 
with open("../model_stash/tasktype.pkl", "rb") as file:
    task_model = pickle.load(file)
with open("../model_stash/difficulty.pkl", "rb") as file:
    diff_model = pickle.load(file)
with open("../model_stash/cat_scaler.pkl", "rb") as file:
    scaler = pickle.load(file)
with open("../model_stash/pro_scaler.pkl", "rb") as file:
    pro_scaler = pickle.load(file)
with open("../model_stash/model.pkl", "rb") as file:
    procrastination_model = pickle.load(file)

def grep(desc:str,embedder):
    emb = embedder.encode(desc)
    emb_2d = np.array(emb).reshape(1, -1)
    emb_2d=scaler.transform(emb_2d)
    tasktype = task_model.predict(emb_2d)
    diff = diff_model.predict(emb_2d)
    return diff, tasktype

def one_hot(value: int, start: int, end: int) -> list[int]:
  if not start <= value <= end:
    raise ValueError(f"Value {value} must be between {start} and {end}")
  return [1 if i == value else 0 for i in range(start, end + 1)]

def run(desc:str,day:int,sleep:int,urg:int,status:int,est:float,embedder):
    diff, typ= grep(desc,embedder)
    diff=diff.astype(int)
    case = [diff.item(),sleep,urg,est]
    case= case +one_hot(day,1,7)+one_hot(status,1,3)+one_hot(typ.astype(int),0,3)
    scale_first  =pro_scaler.transform([case])
    pro_min = procrastination_model.predict(scale_first)
    return scale_first,pro_min

def cancomplete(inputs:list):
    completion_model


