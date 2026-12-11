from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

app = FastAPI()


@app.get("/demo/recognition")
def recognition_demo(scenario: Literal["recognized", "unknown"] = "recognized"):
    candidates = []

    if scenario == "recognized":
        candidates.append({"herb_id": "demo-mint", "name": "薄荷"})

    return {
        "simulated": True,
        "status": scenario,
        "candidates": candidates,
    }

Part = Literal["leaf", "stem", "root", "fruit", "flower", "whole", "unknown"]


@app.get("/demo/preview")
def preview_page():
    return FileResponse(Path(__file__).with_name("recognition_preview.html"))


@app.post("/demo/uploads")
def receive_uploads(
    files: Annotated[list[UploadFile], File()],
    parts: Annotated[list[Part], Form()],
):
    if not 1 <= len(files) <= 3:
        raise HTTPException(status_code=400, detail="请上传 1–3 张图片。")

    if len(files) != len(parts):
        raise HTTPException(status_code=400, detail="每张图片都需要一个部位。")

    return {
        "items": [
            {"filename": file.filename, "part": part}
            for file, part in zip(files, parts)
        ]
    }