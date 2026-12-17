from pydantic import BaseModel


class UserResponse(BaseModel):
    name: str
    email: str


class AuthResponse(BaseModel):
    user: UserResponse | None
