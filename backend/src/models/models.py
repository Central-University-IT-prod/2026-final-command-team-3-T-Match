from typing import TypeVar

from pydantic import BaseModel
from sqlmodel import SQLModel

ModelType = TypeVar("ModelType", bound=SQLModel)
ReadModelType = TypeVar("ReadModelType", bound=BaseModel | SQLModel)
