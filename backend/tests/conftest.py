import pytest

from app.phi import PhiDetector


@pytest.fixture(scope="session")
def detector():
    return PhiDetector()
