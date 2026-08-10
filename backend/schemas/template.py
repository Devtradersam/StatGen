from pydantic import BaseModel


class TemplateCreate(BaseModel):
    template_name: str
    json_data: str


class TemplateResponse(TemplateCreate):
    id: int
    created_at: str

    class Config:
        from_attributes = True
