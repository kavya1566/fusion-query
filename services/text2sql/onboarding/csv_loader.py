import pandas as pd 

def load_csv(uploaded_file):
    """
    Load uploaded csv file into a pandas DataFrame
    """
    try: 
        df = pd.read_csv(uploaded_file)
        return df

    except Exception as e:
        print(f"Error loading CSV: {str(e)}")
        return None