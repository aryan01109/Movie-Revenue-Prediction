import sys
print(f"Python executable: {sys.executable}")
print(f"Python version: {sys.version}")

for mod in ['torch', 'xgboost', 'sklearn', 'sentence_transformers', 'streamlit', 'pandas', 'numpy']:
    try:
        m = __import__(mod)
        print(f"  {mod}: OK (version {getattr(m, '__version__', 'unknown')})")
    except Exception as e:
        print(f"  {mod}: FAILED ({e})")
