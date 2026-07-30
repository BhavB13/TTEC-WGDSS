from sqlalchemy.orm import sessionmaker

from app.database.engine import engine

# Sessions are opened directly as context managers (`with SessionLocal() as
# session:`) and, in async paths, dispatched through `asyncio.to_thread`.
# There is no FastAPI request-scoped session dependency.
SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)
