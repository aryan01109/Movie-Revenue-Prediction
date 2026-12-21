import requests
import json
import os

headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

print("Searching GitHub for repositories with tmdb-5000 credits...")
r = requests.get('https://api.github.com/search/repositories?q=tmdb-5000-credits', headers=headers, timeout=10)
print(f"Status code: {r.status_code}")

if r.status_code == 200:
    items = r.json().get('items', [])
    print(f"Found {len(items)} repositories")
    for repo in items[:15]:
        name = repo['full_name']
        branch = repo.get('default_branch', 'master')
        for fname in ['tmdb_5000_credits.csv', 'data/tmdb_5000_credits.csv', 'dataset/tmdb_5000_credits.csv']:
            raw_url = f'https://raw.githubusercontent.com/{name}/{branch}/{fname}'
            try:
                head = requests.head(raw_url, headers=headers, timeout=5)
                print(f"  {head.status_code} -> {raw_url}")
                if head.status_code == 200:
                    print(f"SUCCESS! Found credits at: {raw_url}")
                    resp = requests.get(raw_url, headers=headers, timeout=30)
                    with open('data/raw/tmdb_5000_credits.csv', 'wb') as f:
                        f.write(resp.content)
                    print(f"Saved {len(resp.content):,} bytes to data/raw/tmdb_5000_credits.csv")
                    exit(0)
            except Exception as e:
                print(f"  Error on {raw_url}: {e}")
else:
    print("GitHub API returned:", r.text[:200])
