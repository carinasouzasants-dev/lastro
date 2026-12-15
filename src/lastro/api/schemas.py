from pydantic import BaseModel


class Accepted(BaseModel):
    id: str
    filename: str
    status: str
    duplicado: bool


class Refused(BaseModel):
    filename: str
    motivo: str


class UploadResult(BaseModel):
    aceitos: list[Accepted]
    recusados: list[Refused]
