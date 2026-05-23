"""
Notebook Schemas
"""
from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime

class NotebookBase(BaseModel):
    name: str
    description: Optional[str] = None
    category: Optional[str] = None

class NotebookCreate(NotebookBase):
    pass

class NotebookResponse(NotebookBase):
    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
        orm_mode = True

class NotebookEntryBase(BaseModel):
    title: str
    content: Optional[str] = None
    entry_type: str
    key_points: Optional[List[str]] = None

class NotebookEntryCreate(NotebookEntryBase):
    notebook_id: int
    images: Optional[List[str]] = None
    metadata: Optional[dict] = None

class NotebookEntryResponse(NotebookEntryBase):
    id: int
    notebook_id: int
    source_type: str
    created_at: datetime

    class Config:
        from_attributes = True
        orm_mode = True

class SaveToNotebookRequest(BaseModel):
    notebook_name: str
    title: str
    content: str
    entry_type: str
    key_points: Optional[List[str]] = None
    auto_organize: bool = True
