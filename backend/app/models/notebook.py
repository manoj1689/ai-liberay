"""
Personal Notebook Models
"""
from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from ..core.database import Base

class Notebook(Base):
    __tablename__ = "notebooks"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    description = Column(Text)
    category = Column(String)  # subject, exam, topic, custom
    user_id = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="notebooks")
    entries = relationship("NotebookEntry", back_populates="notebook")

class NotebookEntry(Base):
    __tablename__ = "notebook_entries"

    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    content = Column(Text)
    entry_type = Column(String)  # explanation, solution, diagram, summary
    key_points = Column(JSON)  # List of key points
    images = Column(JSON)  # List of image URLs/paths
    source_type = Column(String)  # ai_generated, user_created, saved_from_chat
    extra_info = Column(JSON)  # Additional info like topic_id, chapter_id, etc.
    notebook_id = Column(Integer, ForeignKey("notebooks.id"))
    created_at = Column(DateTime, default=datetime.utcnow)

    notebook = relationship("Notebook", back_populates="entries")

class AIAutoSave(Base):
    """Auto-saved content from AI interactions"""
    __tablename__ = "ai_auto_saves"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    conversation_id = Column(String)
    content_type = Column(String)  # explanation, solution, diagram
    title = Column(String)
    content = Column(Text)
    key_points = Column(JSON)
    related_topic_id = Column(Integer, ForeignKey("topics.id"), nullable=True)
    saved_to_notebook = Column(Integer, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
