"""
Content API Tests
"""
import pytest
from fastapi.testclient import TestClient

def test_get_classes(client: TestClient):
    """Test getting all school classes."""
    response = client.get("/api/v1/content/classes")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_get_competitive_exams(client: TestClient):
    """Test getting competitive exams."""
    response = client.get("/api/v1/content/competitive-exams")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_get_education_fields(client: TestClient):
    """Test getting higher education fields."""
    response = client.get("/api/v1/content/higher-education/fields")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_get_novels(client: TestClient):
    """Test getting novels."""
    response = client.get("/api/v1/content/novels")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_search_content(client: TestClient):
    """Test content search."""
    response = client.get("/api/v1/content/search?q=mathematics")
    assert response.status_code == 200
    data = response.json()
    assert "topics" in data
    assert "exercises" in data
