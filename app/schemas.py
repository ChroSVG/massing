
from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class PossibilityOut(BaseModel):
    item_name: str
    max_drop: int

class ItemOut(BaseModel):
    name: str
    rarity: int
    description: str
    properties: Dict[str, Any]
    splicing: Optional[List[str]]
    possibilities: List[PossibilityOut]
