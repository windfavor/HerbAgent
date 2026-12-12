import asyncio
from contextlib import asynccontextmanager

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
