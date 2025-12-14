from pydantic import BaseModel
from typing import List, Dict, Any
# Pydantic model for the add_to_memory endpoint
class AddMemoryRequest(BaseModel):
    model_response: str
    user_response: str
    user_id: str
    thread_id: str

# Pydantic model for the search_memory endpoint
class SearchMemoryRequest(BaseModel):
    query: List[str]
    user_id: str
    thread_id: str