import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

from routes_accounts import router as accounts_router
from scheduler import start_scheduler

app = FastAPI(title="QuantEdge Journal API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # tighten for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(accounts_router)

@app.on_event("startup")
def _startup():
    app.state.scheduler = start_scheduler()

@app.on_event("shutdown")
def _shutdown():
    app.state.scheduler.shutdown(wait=False)

@app.get("/health")
def health():
    return {"ok": True}
