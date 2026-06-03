from typing import Dict, Any, List
from fastapi import Depends, HTTPException, Query
from bson import ObjectId
import logging

from core.database import (
    notifications_collection,
    courses_collection,
    users_collection,
    courses_versions_collection,
)
from helper_function.apis_requests import get_current_user


logger = logging.getLogger(__name__)


# 🔹 Utility Functions
def normalize_object_id(value):
    """Ensure value is ObjectId."""
    if isinstance(value, ObjectId):
        return value
    if isinstance(value, str) and ObjectId.is_valid(value):
        return ObjectId(value)
    return None


def calculate_pagination(page: int, limit: int, total: int) -> Dict[str, Any]:
    total_pages = (total + limit - 1) // limit
    return {
        "current_page": page,
        "total_pages": total_pages,
        "total_notifications": total,
        "limit": limit,
    }


# 🔹 Main Controller
async def get_notifications(
    token: str = Depends(get_current_user),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
) -> Dict[str, Any]:
    """
    Optimized notification fetch with bulk course and instructor lookup.
    """

    try:
        # 1️⃣ Pagination Setup
        skip = (page - 1) * limit

        total_notifications = await notifications_collection.count_documents({})

        notifications = await (
            notifications_collection
            .find({})
            .sort("_id", -1)
            .skip(skip)
            .limit(limit)
            .to_list(length=limit)
        )

        if not notifications:
            return {
                "success": True,
                "message": "No notifications found",
                "data": [],
                "pagination": calculate_pagination(page, limit, total_notifications),
            }


        # 2️⃣ Collect Course IDs (Bulk Fetch)
        course_ids = []
        for n in notifications:
            course_oid = normalize_object_id(n.get("course_id"))
            if course_oid:
                course_ids.append(course_oid)

        # Remove duplicates
        course_ids = list(set(course_ids))

        # 3️⃣ Bulk Fetch Courses (Projection)
        courses_cursor = courses_collection.find(
            {"_id": {"$in": course_ids}},
            {"title": 1, "instructor_id": 1, "created_at": 1}
        )

        courses = await courses_cursor.to_list(length=None)

        course_map = {course["_id"]: course for course in courses}

        # 3️⃣b Bulk Fetch Latest Course Versions
        versions_cursor = courses_versions_collection.find(
            {"course_id": {"$in": course_ids}},
            {"course_id": 1, "status": 1, "status_message": 1, "actions": 1, "base_version": 1}
        )
        versions = await versions_cursor.to_list(length=None)

        # Keep only the latest version per course (highest base_version)
        version_map = {}
        for v in versions:
            cid = v["course_id"]
            if cid not in version_map or v.get("base_version", 0) > version_map[cid].get("base_version", 0):
                version_map[cid] = v


        # 4️⃣ Collect Instructor IDs (Bulk Fetch)
        instructor_ids = []

        for course in courses:
            ids = course.get("instructor_id", [])
            if isinstance(ids, list) and ids:
                instructor_ids.append(ids[0])  # first instructor only

        instructor_ids = list(set(instructor_ids))

        instructors_cursor = users_collection.find(
            {"_id": {"$in": instructor_ids}},
            {"name": 1}
        )

        instructors = await instructors_cursor.to_list(length=None)

        instructor_map = {inst["_id"]: inst.get("name", "Unknown") for inst in instructors}


        # 5️⃣ Build Response
        def serialize(obj):
            if isinstance(obj, ObjectId):
                return str(obj)
            if isinstance(obj, dict):
                return {k: serialize(v) for k, v in obj.items()}
            if isinstance(obj, list):
                return [serialize(i) for i in obj]
            return obj

        notifications_list: List[Dict[str, Any]] = []

        for notification in notifications:
            course_oid = normalize_object_id(notification.get("course_id"))
            course = course_map.get(course_oid)

            instructor_name = "Unknown"
            course_title = ""
            created_at = ""

            if course:
                instructor_ids_list = course.get("instructor_id", [])
                if instructor_ids_list:
                    instructor_name = instructor_map.get(instructor_ids_list[0], "Unknown")
                course_title = course.get("title", "")
                created_at = course.get("created_at", "")
                if created_at and hasattr(created_at, "isoformat"):
                    created_at = created_at.isoformat()

            version = version_map.get(course_oid, {}) if course_oid else {}

            notifications_list.append({
                "_id": str(notification["_id"]),
                "course_id": str(course_oid) if course_oid else "",
                "course_title": course_title,
                "instructor_name": instructor_name,
                "created_at": created_at,
                "is_read": notification.get("is_read", False),
                "version_status": version.get("status", ""),
                "version_status_message": version.get("status_message", ""),
                "version_actions": serialize(version.get("actions", [])),
            })

        # 6️⃣ Final Response
        return {
            "success": True,
            "message": f"Retrieved {len(notifications_list)} notifications successfully",
            "data": notifications_list,
            "pagination": calculate_pagination(page, limit, total_notifications),
        }

    except Exception as e:
        logger.error("Error fetching notifications", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Something went wrong while fetching notifications"
        )