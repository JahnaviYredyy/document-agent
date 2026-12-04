from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class DocumentResponse(BaseModel):
    id:int
    original_name:str
    file_type:str
    status:str

@app.get("/documents/{document_id}",response_model=DocumentResponse)
def get_document(document_id:int):
    return{
        "id":document_id,
        "original_name":"company_policy.txt",
        "file_type":".txt",
        "status":"imported",
        "internal_note":"This field will not be returned"
    }
    