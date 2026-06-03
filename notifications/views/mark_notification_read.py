from typing import Dict, Any
from fastapi import Depends, HTTPException
from bson import ObjectId
import logging

from core.database import notifications_collection
from helper_function.apis_requests import get_current_user


logger = logging.getLogger(__name__)


# ==========================================================
# 🔹 Utility Functions
# ==========================================================

def validate_object_id(notification_id: str) -> ObjectId:
    """Validate and convert notification_id to ObjectId."""
    if not ObjectId.is_valid(notification_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid notification ID"
        )
    return ObjectId(notification_id)


# ==========================================================
# 🔹 Main Controller
# ==========================================================

async def mark_notification_read(
    notification_id: str,
    token: str = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Mark a notification as read.
    """

    try:
        # --------------------------------------------------
        # 1️⃣ Validate Notification ID
        # --------------------------------------------------
        notification_oid = validate_object_id(notification_id)

        # --------------------------------------------------
        # 2️⃣ Update Notification
        # --------------------------------------------------
        result = await notifications_collection.update_one(
            {"_id": notification_oid},
            {"$set": {"is_read": True}}
        )

        # --------------------------------------------------
        # 3️⃣ Handle Not Found Case
        # --------------------------------------------------
        if result.matched_count == 0:
            return {
                "success": False,
                "message": "Notification not found"
            }

        # Optional optimization: check if already read
        # if result.modified_count == 0:
        #     return {
        #         "success": True,
        #         "message": "Notification already marked as read"
        #     }

        # --------------------------------------------------
        # 4️⃣ Success Response
        # --------------------------------------------------
        return {
            "success": True,
            "message": "Notification marked as read successfully"
        }

    except HTTPException:
        raise

    except Exception as e:
        logger.error(
            f"Error marking notification {notification_id} as read: {str(e)}",
            exc_info=True
        )
        raise HTTPException(
            status_code=500,
            detail="Something went wrong while updating notification"
        )