
from typing import List, Optional
from sqlmodel import Field, Relationship, SQLModel

class Item(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    rarity: int
    description: str

    properties: List["Property"] = Relationship(back_populates="item")
    splicing: List["Splicing"] = Relationship(back_populates="item")
    possibilities: List["Possibility"] = Relationship(back_populates="item")


class Property(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    key: str
    value: str
    item_id: int = Field(foreign_key="item.id")

    item: Item = Relationship(back_populates="properties")


class Splicing(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    item1_name: str
    item2_name: str
    item_id: int = Field(foreign_key="item.id")

    item: Item = Relationship(back_populates="splicing")

class Possibility(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    item_name: str
    max_drop: int
    item_id: int = Field(foreign_key="item.id")

    item: Item = Relationship(back_populates="possibilities")
