from .knowledge.herbs import router as herbs_router
from .recognition_demo import app

app.include_router(herbs_router)
