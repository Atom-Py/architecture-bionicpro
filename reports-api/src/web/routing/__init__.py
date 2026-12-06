from robyn import SubRouter

from web.routing.reports import reports_router

root_router = SubRouter(prefix="")
root_router.include_router(reports_router)
