import joblib

try:
    prep = joblib.load("model/movie_preprocessor.pkl")
    print("Preprocessor type:", type(prep))
    if hasattr(prep, 'transformers_'):
        print("Transformers:")
        for name, trans, cols in prep.transformers_:
            print(f"  {name}: cols={cols}, trans={type(trans)}")
    elif hasattr(prep, 'named_transformers_'):
        print("Named transformers:", prep.named_transformers_)
    else:
        print("Attributes:", dir(prep))
except Exception as e:
    print("Error:", e)
