from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
import os

from app.agent import Agent

app = FastAPI(
    title="TechCorp Ops Agent",
    description="AI agent that answers TechCorp questions using Gemini + tools",
    version="1.0.0",
)

agent = Agent(
    db_path="data/techcorp.db",
    api_key=os.getenv("GOOGLE_API_KEY"),
)


class QueryRequest(BaseModel):
    question: str
    user_id: str
    user_role: Optional[str] = "engineer"


# POST /agent/query
@app.post("/agent/query")
def query_agent(request: QueryRequest):
    """Answer a TechCorp question using the AI agent."""
    try:
        result = agent.query(
            request.question,
            user_id=request.user_id,
            user_role=request.user_role,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# GET /agent/metrics
@app.get("/agent/metrics")
def get_metrics():
    """Return cumulative token usage and cost metrics."""
    return agent.get_metrics()


# GET /health
@app.get("/health")
def health():
    """Health check endpoint."""
    return {"status": "ok", "tools": list(agent.tools.keys())}
