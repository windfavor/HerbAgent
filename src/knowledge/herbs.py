from uuid import uuid4

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/api/v1/herbs")

DEMO_MINT = {
    "herb_id": "demo_mint",
    "name": "薄荷",
    "aliases": [],
    "origins": [],
    "facts": [],
    "graph_version": "demo",
}

# Keep the existing recognition candidate ID usable with the demo card.
HERBS = {"demo_mint": DEMO_MINT, "demo-mint": DEMO_MINT}


@router.get("/{herb_id}")
def get_herb(herb_id: str):
    herb = HERBS.get(herb_id)
    trace_id = uuid4().hex
    if herb is None:
        return JSONResponse(
            status_code=404,
            content={
                "code": "NOT_FOUND",
                "message": "未找到该药材",
                "data": None,
                "trace_id": trace_id,
            },
        )
    return {"code": "OK", "message": "请求成功", "data": herb, "trace_id": trace_id}
