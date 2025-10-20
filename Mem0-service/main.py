from fastapi import FastAPI, HTTPException


from memory import add_to_memory, search_memory
from schemas import *


from dotenv import load_dotenv
import os

# Load environment variables from .env file
load_dotenv()

from mem0 import AsyncMemory, Memory

mem0_gemini = os.getenv('mem0_gemini')

config = {
    "vector_store": {
        "provider": "chroma",
        "config": {
            "collection_name": "test",
            "path": "db",
        }
    },
    "embedder": {
        "provider": "gemini",
        "config": {
            "model": "models/text-embedding-004",  
            "api_key": mem0_gemini
            }
    },
    "llm": {
        "provider": "gemini",
        "config": {
            "model": "gemini-2.5-flash",
            "api_key": mem0_gemini
        }
    }
}

memory = Memory.from_config(config)
#memory.reset() # doing this will result a complete wipe of the database!!. do not do this unless you want to start fresh in development. never do this in production.


# Initialize the FastAPI app
app = FastAPI()

@app.get("/health")
async def health():
    return {"status": "ok"}

# Endpoint to add a user-assistant interaction to memory
@app.post("/add_to_memory")
async def add_memory_endpoint(request: AddMemoryRequest):
    try:
        #print("called add_to_memory ")
        #print(request)
        add_to_memory(memory, request.model_response, request.user_response, request.user_id, request.thread_id)
        return {"message": "Memory added successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to add to memory: {e}")

# Endpoint to search memory
@app.post("/search_memory")
async def search_memory_endpoint(request: SearchMemoryRequest):
    try:
        #print("called search_memory ")
        results = search_memory(memory, request.query, request.user_id, request.thread_id)
        return {"results": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to search memory: {e}")
    


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8009)