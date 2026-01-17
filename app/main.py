
from fastapi import FastAPI, Depends, HTTPException
from sqlmodel import select, SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.orm import selectinload

from . import models
from . import schemas
from .utils import scrapt_item

DATABASE_URL = "sqlite+aiosqlite:///database.db"

engine = create_async_engine(DATABASE_URL, echo=True)

app = FastAPI()

@app.on_event("startup")
async def on_startup():
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)

async def get_session() -> AsyncSession:
    async with AsyncSession(engine) as session:
        yield session

@app.post("/scrape/", response_model=schemas.ItemOut)
async def scrape_item(item_name: str, session: AsyncSession = Depends(get_session)):
    html_content = await scrapt_item.get_online_html(item_name)
    if not html_content:
        raise HTTPException(status_code=404, detail="Item not found on wiki")

    soup = scrapt_item.BeautifulSoup(f"<html><body>{html_content}</body></html>", 'html.parser')
    data = scrapt_item.extract_data(soup)

    if "error" in data:
        raise HTTPException(status_code=500, detail=data["error"])

    result = await session.execute(
        select(models.Item)
        .where(models.Item.name == data['name'])
        .options(
            selectinload(models.Item.properties),
            selectinload(models.Item.splicing),
            selectinload(models.Item.possibilities)
        )
    )
    item = result.scalars().first()

    if not item:
        item = models.Item(name=data['name'])
        session.add(item)

    item.rarity = int(data['rarity'])
    item.description = data['description']

    item.properties = [models.Property(key=key, value=str(value)) for key, value in data.get("properties", {}).items()]
    
    item.splicing = []
    if data.get("splicing"):
        item.splicing.append(models.Splicing(item1_name=data["splicing"][0], item2_name=data["splicing"][1]))

    item.possibilities = [models.Possibility(item_name=p["item_name"], max_drop=p["max_drop"]) for p in data.get("possibilities", [])]

    await session.commit()
    await session.refresh(item, attribute_names=["properties", "splicing", "possibilities"])

    properties_dict = {prop.key: prop.value for prop in item.properties}
    splicing_list = [s.item1_name, s.item2_name] if item.splicing else None
    
    return schemas.ItemOut(
        name=item.name,
        rarity=item.rarity,
        description=item.description,
        properties=properties_dict,
        splicing=splicing_list,
        possibilities=[schemas.PossibilityOut(item_name=p.item_name, max_drop=p.max_drop) for p in item.possibilities],
    )
