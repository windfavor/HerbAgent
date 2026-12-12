import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse

from fastapi.concurrency import run_in_threadpool

from .knowledge.chat import router as chat_router
from .knowledge.chat_store import ChatStore
from .knowledge.formulas import router as formulas_router
from .knowledge.herbs import router as herbs_router
from .recognition_demo import app

recognition_lifespan = app.router.lifespan_context


@asynccontextmanager
async def lifespan(app):
    async with recognition_lifespan(app):
        app.state.chat_store = await run_in_threadpool(
            ChatStore, app.state.upload_store
        )
        app.state.chat_capacity = asyncio.Semaphore(4)
        yield


app.router.lifespan_context = lifespan
app.include_router(herbs_router)
app.include_router(chat_router)
app.include_router(formulas_router)

FRONTEND_DIST = Path(__file__).with_name("frontend") / "dist"


@app.get("/herbs", include_in_schema=False)
@app.get("/herbs/{route_id}", include_in_schema=False)
@app.get("/chat", include_in_schema=False)
@app.get("/formulas", include_in_schema=False)
@app.get("/formulas/{route_id}", include_in_schema=False)
@app.get("/association-rules", include_in_schema=False)
def knowledge_page():
    index = FRONTEND_DIST / "index.html"
    if not index.is_file():
        raise HTTPException(503, "请先运行 npm --prefix src/frontend run build。")
    return FileResponse(index, headers={"Cache-Control": "no-cache"})


@app.get("/assets/{name}", include_in_schema=False)
def knowledge_asset(name: str):
    asset = FRONTEND_DIST / "assets" / name
    if name != Path(name).name or not asset.is_file():
        raise HTTPException(404)
    return FileResponse(asset, headers={"Cache-Control": "public, max-age=31536000, immutable"})
