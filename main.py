from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import FastAPI, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from database import get_db, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(
    title="RepoSpec Read API",
    version="1.0.0",
    lifespan=lifespan
)


# Health check
@app.get("/")
async def health():
    return {
        "service": "RepoSpec Read API",
        "status": "running"
    }


# Database health check
@app.get("/health/db")
async def database_health(
    db: AsyncSession = Depends(get_db)
):
    try:
        await db.execute(text("SELECT 1"))

        return {
            "database": "connected",
            "status": "healthy"
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )


# Get all public repositories
@app.get("/api/v1/repositories")
async def get_public_repositories(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    try:
        offset = (page - 1) * size

        count_query = text("""
            SELECT COUNT(*)
            FROM github_repositories
            WHERE is_private = FALSE
        """)

        total = await db.scalar(count_query)

        query = text("""
            SELECT
                id,
                github_repository_id,
                name,
                full_name,
                description,
                html_url,
                created_at,
                updated_at
            FROM github_repositories
            WHERE is_private = FALSE
            ORDER BY updated_at DESC
            LIMIT :limit
            OFFSET :offset
        """)

        result = await db.execute(
            query,
            {
                "limit": size,
                "offset": offset
            }
        )

        repositories = [
            dict(row)
            for row in result.mappings().all()
        ]

        return {
            "page": page,
            "size": size,
            "total_elements": total,
            "total_pages": (total + size - 1) // size,
            "count": len(repositories),
            "repositories": repositories
        }

    except Exception:
        import logging
        logging.exception("Unable to fetch repositories")

        raise HTTPException(
            status_code=500,
            detail="Unable to fetch repositories"
        )


# Get one public repository by UUID
@app.get("/api/v1/repositories/{repository_id}")
async def get_repository(
    repository_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    try:
        query = text("""
            SELECT
                id,
                github_repository_id,
                name,
                full_name,
                description,
                html_url,
                created_at,
                updated_at
            FROM github_repositories
            WHERE id = :repository_id
              AND is_private = FALSE
        """)

        result = await db.execute(
            query,
            {"repository_id": repository_id}
        )

        repository = result.mappings().first()

        if repository is None:
            raise HTTPException(
                status_code=404,
                detail="Repository not found"
            )

        return dict(repository)

    except HTTPException:
        raise

    except Exception:
        import logging
        logging.exception("Unable to fetch repository")

        raise HTTPException(
            status_code=500,
            detail="Unable to fetch repository"
        )
