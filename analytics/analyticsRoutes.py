from fastapi import APIRouter
from analytics.views.get_analytics import get_analytics
from analytics.views.top_performing_courses import get_top_performing_courses
from analytics.views.least_performing_courses import get_least_performing_courses

analytics_router = APIRouter(prefix="/admin", tags=["Analytics"])

analytics_router.add_api_route("/total_analytics", get_analytics, methods=["GET"], description="Get platform analytics")
analytics_router.add_api_route("/analytics/top-performing-courses", get_top_performing_courses, methods=["GET"], description="Get top 10 courses by rating")
analytics_router.add_api_route("/analytics/least-performing-courses", get_least_performing_courses, methods=["GET"], description="Get least 10 courses by rating")
