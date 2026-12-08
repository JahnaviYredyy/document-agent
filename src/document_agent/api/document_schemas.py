#This file defines api request/response data structures
from datetime import datetime
from pydantic import BaseModel, ConfigDict
from typing import Any

class DocumentResponse(BaseModel):                #Basemodel is the base class provided by pydantic
    """Defines the document information returned by the api"""
    model_config = ConfigDict(from_attributes=True)

    id:str
    original_name:str
    file_type:str
    size_bytes:int 
    status:str
    imported_at:datetime
    page_count:int |None = None
    preview: dict[str,Any] |None = None



