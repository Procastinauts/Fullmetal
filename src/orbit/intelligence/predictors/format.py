from intelligence.predictors.procrastinate import run

days = {"fri": 1, "mon": 2, "sat": 3, "sun": 4,"thu":5,"tue":6,"wed":7}
life_event={"project":1,"holiday":2,"normal":3}

def main():
    print("What day will this Assignment/Project be due")
    while True:
        choice = input("Selection: ").strip()
        if choice[:3].lower() in days:
            day = days[choice[:3].lower()]
            break 
        print("Invalid selection.") 
    
    print("What is your Life Context Currently? (Project,Holiday, Normal)")
    while True:
        choice = input("Selection: ").strip()
        if choice.lower() in life_event:
            status = life_event[choice.lower()]
            break 
        print("Invalid selection.")
    print("What is the Description of this Assignment/Project (Make it Longer than 23 Letters)")
    while True:
        choice = input("Task Description: ").strip()
        if len(choice) > 23:
            desc= choice
            break 
        print("Invalid Its Shorter than 23 Letters, Unable to Infer Much.")
    while True:
        choice = input("How Many Hours Have you Slept?: ").strip()
        if 24 >= int(choice) >=0 :
            sleep = choice
            break 
        print("Invalid Amount or you Slept Impossibly Long") 
    print("What is your estimation for how long this Assignment/Project will be working on? ") 
    print("Input as Minutes (if the task is shorter than 5 minutes its not worth putting in)")
    while True:
        
        choice = input("Select an Amount: ").strip()
        if int(choice) > 5:
            est = choice
            break 
        print("Invalid Amount.")
    print("How Urgent is this Assignment/Project")            
    while True:
        choice = input("Select Your Level (1-10): ").strip()
        if 10 >= int(choice) >= 0 :
            urg = choice
            break 
        print("You must be really Stressed.")   
    print(f"{run(desc=desc,day=day,sleep=sleep,urg=urg,status=status,est=est).item()} minutes")

if __name__ == "__main__":
    main()

    