from typing import Dict, Any
from fastapi import Depends, HTTPException
from bson import ObjectId
import logging

from core.database import sliders_collection
from helper_function.video_upload import delete_from_tencent_vod
from helper_function.apis_requests import get_current_user


logger = logging.getLogger(__name__)


# ==========================================================
# 🔹 Utility Functions
# ==========================================================

def validate_object_id(slider_id: str) -> ObjectId:
    """Validate and convert slider_id to ObjectId."""
    if not ObjectId.is_valid(slider_id):
        raise HTTPException(status_code=400, detail="Invalid slider ID")
    return ObjectId(slider_id)


async def get_slider_or_404(slider_oid: ObjectId) -> Dict[str, Any]:
    """Fetch slider or raise 404."""
    slider = await sliders_collection.find_one({"_id": slider_oid})
    if not slider:
        raise HTTPException(status_code=404, detail="Slider not found")
    return slider


async def delete_slider_image(slider: Dict[str, Any]) -> None:
    """
    Delete associated image from Tencent VOD.
    Failure here should not stop slider deletion.
    """
    try:
        file_id = slider.get("image", {}).get("fileId")
        if file_id:
            await delete_from_tencent_vod(file_id)
    except Exception as e:
        logger.warning(
            f"Tencent cleanup failed for slider {slider.get('_id')}: {str(e)}"
        )


# ==========================================================
# 🔹 Main Controller
# ==========================================================

async def delete_slider(
    slider_id: str,
    token: str = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Delete a slider and its associated image (if exists).
    """

    try:
        # --------------------------------------------------
        # 1️⃣ Validate Slider ID
        # --------------------------------------------------
        slider_oid = validate_object_id(slider_id)

        # --------------------------------------------------
        # 2️⃣ Fetch Slider
        # --------------------------------------------------
        slider = await get_slider_or_404(slider_oid)

        # --------------------------------------------------
        # 3️⃣ Delete Associated Image (Safe Cleanup)
        # --------------------------------------------------
        await delete_slider_image(slider)

        # --------------------------------------------------
        # 4️⃣ Delete Slider from Database
        # --------------------------------------------------
        await sliders_collection.delete_one({"_id": slider_oid})

        # --------------------------------------------------
        # 5️⃣ Return Success Response
        # --------------------------------------------------
        return {
            "status": 200,
            "message": "Slider deleted successfully"
        }

    except HTTPException:
        raise

    except Exception as e:
        logger.error(
            f"Failed to delete slider {slider_id}: {str(e)}",
            exc_info=True
        )
        raise HTTPException(
            status_code=500,
            detail="Failed to delete slider"
        )