import requests

urls = [
    "https://raw.githubusercontent.com/yashasvipillay/TMDB-5000-Movie-Dataset/master/tmdb_5000_movies.csv",
    "https://raw.githubusercontent.com/stefan-j/tmdb-5000-movie-dataset/master/tmdb_5000_movies.csv",
    "https://raw.githubusercontent.com/datasets/the-movies-dataset/master/movies_metadata.csv",
    "https://raw.githubusercontent.com/ashokchauhan/TMDB-5000-Movie-Dataset/master/tmdb_5000_movies.csv",
    "https://raw.githubusercontent.com/architagr/Movie-Recommendation-System/master/tmdb_5000_movies.csv",
    "https://raw.githubusercontent.com/priyanshuuu/Movie-Recommendation-System/master/tmdb_5000_movies.csv",
    "https://raw.githubusercontent.com/priyanshuuu/Movie-Recommendation-System/master/tmdb_5000_credits.csv"
]

for url in urls:
    try:
        r = requests.head(url, timeout=5)
        print(f"{r.status_code} -> {url}")
        if r.status_code == 200:
            print("FOUND WORKING URL:", url)
    except Exception as e:
        print(f"Error {url}: {e}")
