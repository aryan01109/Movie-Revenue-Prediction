import pandas as pd

df = pd.read_csv("data/raw/tmdb_5000_movies.csv")
print("Total rows:", len(df))
valid = df[(df["budget"] > 0) & (df["revenue"] > 0)]
print("Valid rows (budget > 0 and revenue > 0):", len(valid))
print("Years range:", valid["release_date"].dropna().str[:4].min(), "to", valid["release_date"].dropna().str[:4].max())
print(valid[["title", "budget", "revenue", "release_date"]].head(10))
