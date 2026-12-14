from alembic.config import Config
from alembic import command
from db import seed, os
import uvicorn

if __name__ == "__main__":
    command.upgrade(Config("alembic.ini"), "head")
    seed()
    port = int(os.getenv("PORT", 8000))
    if not 1 <= port <= 65535:
        raise ValueError("Porta inválida")
    uvicorn.run("app:app", port=port, host="127.0.0.1", access_log=False)
