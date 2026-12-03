import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import config
from app.exceptions import ValidationError, UserNotFoundError, TaskNotFoundError
from app.routers import users, tasks

app = FastAPI(title="User System Pro", version="3.0.0")

app.include_router(users.router)
app.include_router(tasks.router)

logger = logging.getLogger(__name__)


def setup_logging() -> None:
    logging.basicConfig(
        level=config.LOG_LEVEL,
        format="%(asctime)s | %(levelname)-8s | %(name)s:%(lineno)d | %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(config.BASE_DIR / 'app.log', encoding='utf-8'),
        ]
    )
setup_logging()

@app.exception_handler(ValidationError)
def validation_error_handler(request:Request, exc:ValidationError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(UserNotFoundError)
def user_not_found_handler(request:Request, exc:UserNotFoundError):
    return JSONResponse(status_code=404, content={"detail": str(exc)})

@app.exception_handler(TaskNotFoundError)
def task_not_found_handler(request:Request, exc:TaskNotFoundError):
    return JSONResponse(status_code=404, content={"detail": str(exc)})