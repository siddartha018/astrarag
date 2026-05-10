import asyncio
from sqlalchemy import select
from app.core.database import AsyncSessionLocal, init_db
from app.models.knowledge_base import KnowledgeBase

async def main():
    # Make sure all tables are initialized
    print("Initializing DB...")
    await init_db()
    
    async with AsyncSessionLocal() as db:
        try:
            print("Querying knowledge_bases...")
            stmt = select(KnowledgeBase)
            res = await db.execute(stmt)
            kbs = res.scalars().all()
            print(f"Success! Found {len(kbs)} knowledge bases.")
        except Exception as e:
            print("ERROR querying knowledge_bases:", e)

if __name__ == "__main__":
    asyncio.run(main())
