import pickle
from category import grep

with open("./model_stash/pro_scaler.pkl", "rb") as file:
    scaler = pickle.load(file)
with open("./model_stash/model.pkl", "rb") as file:
    model = pickle.load(file)

def one_hot(value: int, start: int, end: int) -> list[int]:
  if not start <= value <= end:
    raise ValueError(f"Value {value} must be between {start} and {end}")
  return [1 if i == value else 0 for i in range(start, end + 1)]


def run(desc:str,day:int,sleep:int,urg:int,status:int,est:float):
    diff, typ= grep(desc)
    diff=diff.astype(int)
    case = [diff.item(),sleep,urg,est]
    case= case +one_hot(day,1,7)+one_hot(status,1,3)+one_hot(typ.astype(int),0,3)
    scale_first  =scaler.transform([case])
    return model.predict(scale_first)



