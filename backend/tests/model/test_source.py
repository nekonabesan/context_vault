import pytest
from pydantic import ValidationError
from context_vault.models.source import SourceConfig


def test_source_config_github_repo() -> None:
    with pytest.raises(ValidationError):
        src = SourceConfig(url="https://github.com")
        

def test_source_config_github_repo_with_git_suffix() -> None:
    with pytest.raises(ValidationError):
        src = SourceConfig(url="https://github.com/fastapi")


def test_source_config_github_tree_subpath() -> None:
    with pytest.raises(ValidationError):
        src = SourceConfig(url="https://github.com")


def test_source_config_web_url() -> None:
    src = SourceConfig(url="https://github.com/nekonabesan/research_agent_hub.git")
    assert src.is_github is True
    assert src.name == "research_agent_hub"
    assert src.repo_url == "https://github.com/nekonabesan/research_agent_hub.git"
    assert src.branch is None
    assert src.subpath is None
    assert src.version == "latest"

@pytest.mark.parametrize(
    "invalid_url",
    [
        "",
        "   ",
        "not-a-url",
        "ftp://example.com",
        "https://github.com",
    ],
)
def test_source_config_rejects_invalid_urls(invalid_url: str) -> None:
    with pytest.raises(ValidationError):
        SourceConfig(url=invalid_url)

