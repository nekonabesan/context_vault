import pytest
from pydantic import ValidationError
from context_vault.api.schemas import SearchRequest


def test_search_request_validation() -> None:
    req = SearchRequest(query="FastAPI routing")
    assert req.limit == 5
    assert req.library is None

    with pytest.raises(ValidationError):
        SearchRequest(query="")

    with pytest.raises(ValidationError):
        SearchRequest(query="test", limit=100)
