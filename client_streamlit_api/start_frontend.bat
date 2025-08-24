
@echo off
cd /d %~dp0
if not exist .venv (
  python -m venv .venv
)
call .venv\Scripts\activate.bat
pip install -r requirements.txt
if not exist .env (
  copy .env.example .env
)
python -m streamlit run app.py --server.address localhost --server.port 8501
