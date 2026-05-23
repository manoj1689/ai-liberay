"""
Personal Notebook Endpoints
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from ....core.database import get_db
from ....schemas.notebook import (
    NotebookCreate, NotebookResponse,
    NotebookEntryCreate, NotebookEntryResponse,
    SaveToNotebookRequest
)
from ....models.notebook import Notebook, NotebookEntry, AIAutoSave

router = APIRouter()

@router.get("/", response_model=List[NotebookResponse])
async def get_user_notebooks(
    category: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get all notebooks for current user"""
    # TODO: Get user_id from auth
    user_id = 1  # Placeholder

    query = db.query(Notebook).filter(Notebook.user_id == user_id)
    if category:
        query = query.filter(Notebook.category == category)

    return query.all()

@router.post("/", response_model=NotebookResponse)
async def create_notebook(
    notebook_data: NotebookCreate,
    db: Session = Depends(get_db)
):
    """Create a new notebook"""
    user_id = 1  # Placeholder

    notebook = Notebook(
        **notebook_data.model_dump(),
        user_id=user_id
    )
    db.add(notebook)
    db.commit()
    db.refresh(notebook)
    return notebook

@router.get("/{notebook_id}", response_model=NotebookResponse)
async def get_notebook(notebook_id: int, db: Session = Depends(get_db)):
    """Get notebook details"""
    notebook = db.query(Notebook).filter(Notebook.id == notebook_id).first()
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")
    return notebook

@router.delete("/{notebook_id}")
async def delete_notebook(notebook_id: int, db: Session = Depends(get_db)):
    """Delete a notebook"""
    notebook = db.query(Notebook).filter(Notebook.id == notebook_id).first()
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")

    db.delete(notebook)
    db.commit()
    return {"message": "Notebook deleted"}

# ============ Notebook Entries ============

@router.get("/{notebook_id}/entries", response_model=List[NotebookEntryResponse])
async def get_notebook_entries(
    notebook_id: int,
    entry_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get all entries in a notebook"""
    query = db.query(NotebookEntry).filter(NotebookEntry.notebook_id == notebook_id)
    if entry_type:
        query = query.filter(NotebookEntry.entry_type == entry_type)

    return query.order_by(NotebookEntry.created_at.desc()).all()

@router.post("/{notebook_id}/entries", response_model=NotebookEntryResponse)
async def add_notebook_entry(
    notebook_id: int,
    entry_data: NotebookEntryCreate,
    db: Session = Depends(get_db)
):
    """Add an entry to a notebook"""
    entry = NotebookEntry(
        **entry_data.model_dump(),
        notebook_id=notebook_id,
        source_type="user_created"
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry

@router.delete("/entries/{entry_id}")
async def delete_entry(entry_id: int, db: Session = Depends(get_db)):
    """Delete a notebook entry"""
    entry = db.query(NotebookEntry).filter(NotebookEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Entry not found")

    db.delete(entry)
    db.commit()
    return {"message": "Entry deleted"}

# ============ AI Auto-Save ============

@router.post("/save-from-ai")
async def save_from_ai_chat(
    save_request: SaveToNotebookRequest,
    db: Session = Depends(get_db)
):
    """
    Save content from AI conversation to a notebook.
    User can say: "Save this in my Maths revision notebook"
    """
    user_id = 1  # Placeholder

    # Find or create notebook
    notebook = db.query(Notebook).filter(
        Notebook.user_id == user_id,
        Notebook.name == save_request.notebook_name
    ).first()

    if not notebook:
        notebook = Notebook(
            name=save_request.notebook_name,
            user_id=user_id,
            category="custom"
        )
        db.add(notebook)
        db.commit()
        db.refresh(notebook)

    # Create entry
    entry = NotebookEntry(
        title=save_request.title,
        content=save_request.content,
        entry_type=save_request.entry_type,
        key_points=save_request.key_points,
        source_type="saved_from_chat",
        notebook_id=notebook.id
    )
    db.add(entry)
    db.commit()

    return {
        "message": f"Saved to '{save_request.notebook_name}'",
        "notebook_id": notebook.id,
        "entry_id": entry.id
    }

@router.get("/auto-saved")
async def get_auto_saved_content(
    db: Session = Depends(get_db)
):
    """Get AI auto-saved content not yet organized into notebooks"""
    user_id = 1  # Placeholder

    auto_saves = db.query(AIAutoSave).filter(
        AIAutoSave.user_id == user_id,
        AIAutoSave.saved_to_notebook == False
    ).order_by(AIAutoSave.created_at.desc()).all()

    return auto_saves
