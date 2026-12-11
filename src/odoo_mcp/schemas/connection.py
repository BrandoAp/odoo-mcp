from pydantic import BaseModel


class ConnectionStatus(BaseModel):
    server_version: str
    database: str
    uid: int
    user_name: str
    login: str
    company: str
