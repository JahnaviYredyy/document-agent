#This file creates the fast api application
from fastapi import FastAPI

from document_agent.api.routes import router as documents_router


app = FastAPI(
    title="Document Manager API",
    description="API for importing, listing, and inspecting documents.",
    version="1.0.0",
)


@app.get("/", tags=["Home"])
def home():
    return {
        "message": "Welcome to Document Manager API"
    }


# Register the document routes.
app.include_router(documents_router)
