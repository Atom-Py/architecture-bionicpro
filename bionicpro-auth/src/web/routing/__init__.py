from robyn import SubRouter

from web.routing.api import api_router
from web.routing.auth import auth_router

root_router = SubRouter(prefix="")
root_router.include_router(auth_router)
root_router.include_router(api_router)
