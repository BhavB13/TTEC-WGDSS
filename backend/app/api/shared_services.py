"""Process-wide service singletons shared by the API routers.

`DashboardService` holds its last-known-good weather, forecast, grid, and
generation values as instance state so a degraded upstream source can be
served from cache instead of failing the request. Routers must therefore
share one instance. When each router constructed its own, a value cached by
`/dashboard/snapshot` was invisible to `/recommendations`, and the fallback
raised instead of serving the cached value.
"""

from app.services.dashboard_service import DashboardService

dashboard_service = DashboardService()
