from typing import Dict, Any
from fastapi import Depends, HTTPException
from bson import ObjectId

from core.database import courses_videos_collection
from helper_function.apis_requests import get_current_user


# ==========================================================
# 🔹 Utility Functions
# ==========================================================

def validate_object_id(video_id: str) -> ObjectId:
    """Validate and convert video_id to ObjectId."""
    if not ObjectId.is_valid(video_id):
        raise HTTPException(status_code=400, detail="Invalid video ID")
    return ObjectId(video_id)


async def get_video_or_404(video_oid: ObjectId) -> Dict[str, Any]:
    """Fetch video document or raise 404."""
    video = await courses_videos_collection.find_one({"_id": video_oid})
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    return video

def build_ai_content_response(video: Dict[str, Any]) -> Dict[str, Any]:
    """Extract and format AI generated content."""
    ai_content = video.get("ai_generated_content") or {}

    return {
        "individual_questions": ai_content.get("individual_questions", []),
        "cumulative_questions": ai_content.get("cumulative_questions", []),
        "is_manual": video.get("is_manual", False),
    }


# ==========================================================
# 🔹 Main Controller
# ==========================================================

async def get_video_ai_content(
    video_id: str,
    token: str = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Retrieve AI generated content for a specific video.
    """

    try:
        # --------------------------------------------------
        # 1️⃣ Validate Video ID
        # --------------------------------------------------
        video_oid = validate_object_id(video_id)

        # --------------------------------------------------
        # 2️⃣ Fetch Video Document
        # --------------------------------------------------
        video = await get_video_or_404(video_oid)

        # --------------------------------------------------
        # 3️⃣ Build Response Content
        # --------------------------------------------------
        filtered_content = build_ai_content_response(video)

        # --------------------------------------------------
        # 4️⃣ Return Structured Response
        # --------------------------------------------------
        return {
            "success": True,
            "video_id": video_id,
            "ai_generated_content": filtered_content,
            "is_assignment": bool(video.get("assignment")),
        }

    
    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail="Something went wrong while fetching AI content"
        )