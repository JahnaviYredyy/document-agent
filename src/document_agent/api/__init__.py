
from fastapi import FastAPI
from document_agent.auth.routes import router as documents_router
from document_agent.api.auth_routes import router as auth_router
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Document Manager API",
    description="API for managing documents and user authentication",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1.5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["Home"])
def home():
    return {
        "message": "Welcome to Document Manager API"
    }


app.include_router(documents_router)
app.include_router(auth_router)
