from typing import Dict, Any, List
from fastapi import Depends, HTTPException, Query
from bson import ObjectId
import logging

from core.database import courses_collection, sliders_collection
from helper_function.apis_requests import get_current_user


logger = logging.getLogger(__name__)


# ==========================================================
# 🔹 Utility Functions
# ==========================================================

def normalize_slider_type(slider: Dict[str, Any]) -> str:
    """Handle backward compatibility for slider type."""
    return slider.get("type") or slider.get("slider_type") or ""


def normalize_slider_name(slider: Dict[str, Any]) -> str:
    """Handle backward compatibility for slider name."""
    return slider.get("name") or slider.get("slide_name") or ""


async def fetch_course_basic(course_id: ObjectId) -> Dict[str, Any] | None:
    """Fetch minimal course data."""
    course = await courses_collection.find_one({"_id": course_id})
    if not course:
        return None

    return {
        "course_image_url": (course.get("images") or {}).get("course_image_url", ""),
    }


def calculate_pagination(page: int, limit: int, total: int) -> Dict[str, Any]:
    """Generate pagination metadata."""
    total_pages = (total + limit - 1) // limit

    return {
        "current_page": page,
        "total_pages": total_pages,
        "total_items": total,
        "limit": limit,
        "has_next": page < total_pages,
        "has_prev": page > 1,
    }


# ==========================================================
# 🔹 Core Builder Function (Reusable)
# ==========================================================

async def build_slider_response(
    sliders: List[Dict[str, Any]],
    include_visibility: bool = False,
    include_file_id: bool = False,
) -> List[Dict[str, Any]]:
    """Build structured slider response list."""

    result = []

    for slider in sliders:
        slider_type = normalize_slider_type(slider)

        slider_data = {
            "_id": str(slider["_id"]),
            "name": normalize_slider_name(slider),
            "type": slider_type,
        }

        if include_visibility:
            slider_data["visible"] = slider.get("visible", False)

        # --------------------------------------------------
        # 🔹 Course Type
        # --------------------------------------------------
        if slider_type in {"course", "course_id"} and slider.get("course_id"):
            slider_data["course_id"] = str(slider["course_id"])

            course_data = await fetch_course_basic(slider["course_id"])
            slider_data["image_url"] = (
                (course_data or {}).get("course_image_url")
                or slider.get("image_url", "")
            )

        # --------------------------------------------------
        # 🔹 Redirection / Promotional
        # --------------------------------------------------
        elif slider_type in {"redirection", "promotional", "redirection_link"}:

            slider_data["url"] = slider.get("url", "")

            image_obj = slider.get("image") or {}
            slider_data["image_url"] = image_obj.get("image_url", "")

            if include_file_id:
                slider_data["fileId"] = image_obj.get("fileId", "")

        result.append(slider_data)

    return result


# ==========================================================
# 🔹 Get All Sliders (Paginated)
# ==========================================================

async def get_all_sliders(
    token: str = Depends(get_current_user),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
) -> Dict[str, Any]:
    """Retrieve all sliders with pagination."""

    try:
        skip = (page - 1) * limit

        total_sliders = await sliders_collection.count_documents({})

        sliders = (
            await sliders_collection
            .find()
            .skip(skip)
            .limit(limit)
            .to_list(length=limit)
        )

        formatted_sliders = await build_slider_response(
            sliders,
            include_visibility=True,
            include_file_id=True,
        )

        return {
            "status": 200,
            "message": "Sliders retrieved successfully",
            "data": formatted_sliders,
            "pagination": calculate_pagination(page, limit, total_sliders),
        }

    except Exception as e:
        logger.error("Failed to retrieve sliders", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve sliders"
        )


# ==========================================================
# 🔹 Get Visible Sliders (Public)
# ==========================================================

async def get_visible_sliders(
    token: str = Depends(get_current_user)
) -> Dict[str, Any]:
    """Retrieve only visible sliders for public display."""

    try:
        sliders = await sliders_collection.find({"visible": True}).to_list(None)

        formatted_sliders = await build_slider_response(sliders)

        return {
            "status": 200,
            "message": "Visible sliders retrieved successfully",
            "data": formatted_sliders,
            "total": len(formatted_sliders),
        }

    except Exception:
        logger.error("Failed to retrieve visible sliders", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve visible sliders"
        )