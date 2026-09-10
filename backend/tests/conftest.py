import os

os.environ["DATABASE_URL"] = "sqlite:///./test_api.db"
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    from app.db import engine
    from app.models.review import Base
    from app.main import app

    engine.dispose()
    if os.path.exists("./test_api.db"):
        os.remove("./test_api.db")
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if os.path.exists("./test_api.db"):
        os.remove("./test_api.db")
