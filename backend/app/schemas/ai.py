from pydantic import BaseModel


class AIRequest(BaseModel):
    provider: str
    prompt: str


class AIResponse(BaseModel):
    narration: str
