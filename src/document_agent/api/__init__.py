
from fastapi import FastAPI
from document_agent.auth.routes import router as documents_router
from document_agent.api.auth_routes import router as auth_router

app = FastAPI(
    title="Document Manager API",
    description="API for managing documents and user authentication",
    version="1.0.0",
)


@app.get("/", tags=["Home"])
def home():
    return {
        "message": "Welcome to Document Manager API"
    }


app.include_router(documents_router)
app.include_router(auth_router)
