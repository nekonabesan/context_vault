from urllib.parse import urlparse
from pydantic import (
    BaseModel,
    Field,
    HttpUrl,
    TypeAdapter,
    field_validator,
    model_validator,
)

DOC_EXTENSIONS = (".md", ".mdx", ".rst", ".txt")
_HTTP_URL_ADAPTER = TypeAdapter(HttpUrl)

class SourceConfig(BaseModel):
    url: str
    name: str = ""
    is_github: bool = False
    repo_url: str | None = None
    branch: str | None = None
    subpath: str | None = None
    version: str = "latest"
    extensions: list[str] = Field(default_factory=lambda: list(DOC_EXTENSIONS))

    @field_validator("url", mode="before")
    @classmethod
    def validate_and_strip_url(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("URL must be a non-empty string")

        cleaned = value.strip()
        # Pydantic標準のHttpUrlで構文・スキーム（http/https）・ホスト名を厳密に検証
        _HTTP_URL_ADAPTER.validate_python(cleaned)
        return cleaned


    @model_validator(mode="after")
    def populate_source_metadata(self) -> "SourceConfig":
        parsed = urlparse(self.url)
        host = parsed.netloc.lower()
        parts = [p for p in parsed.path.strip("/").split("/") if p]

        if host in {"github.com", "www.github.com"}:
            if len(parts) < 2:
                raise ValueError(f"GitHub URL must include owner and repository: {self.url}")

            owner = parts[0]
            repo = parts[1].removesuffix(".git")
            self.is_github = True
            self.name = self.name or repo
            self.repo_url = f"https://github.com/{owner}/{repo}.git"

            if len(parts) >= 4 and parts[2] in {"tree", "blob"}:
                self.branch = parts[3]
                if len(parts) > 4:
                    self.subpath = "/".join(parts[4:])
            return self

        slug = (parts[-1] if parts else host).removesuffix(".html").removesuffix(".htm") or host
        self.is_github = False
        self.name = (self.name or slug)[:100]
        return self


class ChunkPayload(BaseModel):
    text: str
    library: str
    version: str
    relative_path: str
    h1: str = ""
    h2: str = ""
    h3: str = ""

