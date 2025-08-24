
TIIOS CAR - Opção 3 (API + Frontend) - pacote completo (v2)
Pastas:
- backend_fastapi/        -> API FastAPI (SQLite local por padrão; mude DATABASE_URL no .env para Postgres em produção).
- client_streamlit_api/   -> App Streamlit consumindo a API. PDFs corrigidos, logo, rodapé. Relatório mensal em PDF no Financeiro.

Como rodar (Windows, cmd.exe):

1) Backend (API)
   cd backend_fastapi
   python -m venv .venv
   .\.venv\Scripts\activate.bat
   pip install -r requirements.txt
   copy .env.example .env
   python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   Acesse: http://localhost:8000/docs

2) Frontend (App)
   cd ..\client_streamlit_api
   python -m venv .venv
   .\.venv\Scripts\activate.bat
   pip install -r requirements.txt
   copy .env.example .env
   python -m streamlit run app.py --server.address localhost --server.port 8501
   Acesse: http://localhost:8501
