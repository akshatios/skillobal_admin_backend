from fastapi import APIRouter, Query, Depends
from notifications.views.get_notifications import get_notifications
from notifications.views.mark_notification_read import mark_notification_read
from helper_function.apis_requests import get_current_user

router = APIRouter(prefix="/admin", tags=["Notifications"])

@router.get("/notifications")
async def get_notifications_route(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    token: str = Depends(get_current_user)
):
    return await get_notifications(token=token, page=page, limit=limit)

@router.put("/notifications/{notification_id}/read")
async def mark_notification_read_route(
    notification_id: str,
    token: str = Depends(get_current_user)
):
    return await mark_notification_read(notification_id=notification_id, token=token)