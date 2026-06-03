from fastapi import HTTPException, Depends, Form, Query
from typing import Literal
from bson import ObjectId
from core.database import courses_collection, courses_versions_collection
from helper_function.apis_requests import get_current_user
from notifications.views.create_notification import create_course_notification
from datetime import datetime
import logging

logger = logging.getLogger(__name__)
async def update_course_status(
    status: Literal["revert", "success"] = Form(...),
    status_message: str = Form(...),
    course_id: str = Query(...),
    token: str = Depends(get_current_user)
):
    """Update course or course_version status and status_message based on course_id"""
    try:
        if not ObjectId.is_valid(course_id):
            return {
                "success": False,
                "message": "Invalid course_id"
            }
        
        now = datetime.now()

        version_doc = await courses_versions_collection.find_one(
            {"$or": [{"course_id": course_id}, {"course_id": ObjectId(course_id)}]}
        )

        if version_doc:
            await courses_versions_collection.update_one(
                {"_id": version_doc["_id"]},
                {"$set": {"status": status, "status_message": status_message, "updated_at": now, "visible": False}}
            )
            await courses_collection.update_one(
                {"_id": ObjectId(course_id)},
                {"$set": {"status": status, "status_message": status_message, "updated_at": now}}
            )
        else:
            course_doc = await courses_collection.find_one({"_id": ObjectId(course_id)})
            if not course_doc:
                return {
                    "success": False,
                    "message": "Course not found"
                }
            await courses_collection.update_one(
                {"_id": ObjectId(course_id)},
                {"$set": {"status": status, "status_message": status_message, "updated_at": now}}
            )
        
        await create_course_notification(course_id)

        return {
            "success": True,
            "message": "Status updated successfully",
            "data": {
                "id": course_id,
                "status": status,
                "status_message": status_message,
                "updated_at": now
            }
        }
        
    except Exception as e:
        logger.error(f"Error updating status: {str(e)}")
        return {
            "success": False,
            "message": "Something went wrong while updating status"
        }