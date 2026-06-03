import asyncio
import logging
from typing import Optional
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from bson import ObjectId

from helper_function.assignment_status_updater import (
    update_assignment_status_for_course,
)
from core.database import courses_videos_collection


logger = logging.getLogger(__name__)


# ==========================================================
# 🔹 Constants
# ==========================================================

VALID_METHODS = {"POST", "PUT", "DELETE"}
TRIGGER_KEYWORDS = {"assignment", "course", "courses", "video", "videos"}


# ==========================================================
# 🔹 Helper Functions
# ==========================================================

def extract_object_id_from_path(path: str) -> Optional[str]:
    """
    Extract potential MongoDB ObjectId from URL path.
    """
    parts = path.strip("/").split("/")

    for i, part in enumerate(parts):
        if part in TRIGGER_KEYWORDS and i + 1 < len(parts):
            candidate = parts[i + 1]
            if ObjectId.is_valid(candidate):
                return candidate

    return None


async def resolve_course_id_from_video(video_id: str) -> Optional[str]:
    """
    If ID belongs to video, fetch its course_id.
    """
    try:
        video = await courses_videos_collection.find_one(
            {"_id": ObjectId(video_id)},
            {"course_id": 1}
        )
        if video and video.get("course_id"):
            return str(video["course_id"])
    except Exception:
        logger.warning("Failed resolving course_id from video")

    return None


def should_trigger_update(method: str, path: str, course_id: Optional[str]) -> bool:
    """
    Determine if assignment update should run.
    """
    if method not in VALID_METHODS:
        return False

    if not course_id:
        return False

    if not any(keyword in path for keyword in TRIGGER_KEYWORDS):
        return False

    return True


# ==========================================================
# 🔹 Middleware
# ==========================================================

class AssignmentStatusMiddleware(BaseHTTPMiddleware):
    """
    Middleware to automatically update `is_assignment`
    field when relevant course/video operations occur.
    """

    async def dispatch(self, request: Request, call_next) -> Response:

        # --------------------------------------------------
        # 1️⃣ Execute Request First
        # --------------------------------------------------
        response = await call_next(request)

        # --------------------------------------------------
        # 2️⃣ Only Proceed for Successful Responses
        # --------------------------------------------------
        if not (200 <= response.status_code < 300):
            return response

        path = request.url.path.lower()
        method = request.method

        # --------------------------------------------------
        # 3️⃣ Extract Potential ObjectId
        # --------------------------------------------------
        course_id = extract_object_id_from_path(path)

        if not course_id:
            return response

        # --------------------------------------------------
        # 4️⃣ Resolve Course ID If It's a Video
        # --------------------------------------------------
        if "video" in path or "assignment" in path:
            resolved_course_id = await resolve_course_id_from_video(course_id)
            if resolved_course_id:
                course_id = resolved_course_id

        # --------------------------------------------------
        # 5️⃣ Trigger Background Update If Needed
        # --------------------------------------------------
        if should_trigger_update(method, path, course_id):
            try:
                asyncio.create_task(
                    update_assignment_status_for_course(course_id)
                )
            except Exception:
                logger.error(
                    "Failed scheduling assignment status update",
                    exc_info=True
                )

        return response