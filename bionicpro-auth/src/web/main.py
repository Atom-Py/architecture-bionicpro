from logging import INFO, basicConfig

from robyn import ALLOW_CORS, Robyn

from config.settings import settings
from web import lifespan, routing

basicConfig(level=INFO)

app = Robyn(__file__)

# The frontend calls the service with the cookie from another origin
ALLOW_CORS(app, origins=[settings.FRONTEND_URL])

lifespan.register(app)

app.include_router(routing.root_router)

if __name__ == "__main__":
    app.start(host=settings.HOST, port=settings.PORT)
