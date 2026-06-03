from typing import Optional, Dict, Any
from fastapi import Depends, HTTPException, Form, UploadFile, File
from bson import ObjectId
from datetime import datetime
from core.database import courses_collection, sliders_collection
from helper_function.apis_requests import get_current_user
from helper_function.image_upload import uploadImageToTencent


VALID_SLIDER_TYPES = {"course", "redirection", "promotional"}


# ==========================================================
# 🔹 Utility Functions
# ==========================================================

def validate_object_id(slider_id: str) -> ObjectId:
    """Validate slider ID."""
    if not ObjectId.is_valid(slider_id):
        raise HTTPException(status_code=400, detail="Invalid slider ID")
    return ObjectId(slider_id)


async def get_slider_or_404(slider_oid: ObjectId) -> Dict[str, Any]:
    """Fetch slider or raise 404."""
    slider = await sliders_collection.find_one({"_id": slider_oid})
    if not slider:
        raise HTTPException(status_code=404, detail="Slider not found")
    return slider


async def validate_course(course_id: str) -> ObjectId:
    """Validate course existence."""
    if not ObjectId.is_valid(course_id):
        raise HTTPException(status_code=400, detail="Invalid course_id format")

    course = await courses_collection.find_one({"_id": ObjectId(course_id)})
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    return ObjectId(course_id)


# ==========================================================
# 🔹 Main Controller
# ==========================================================

async def update_slider(
    slider_id: str,
    token: str = Depends(get_current_user),
    name: Optional[str] = Form(None),
    type: Optional[str] = Form(None),
    visible: Optional[bool] = Form(None),
    course_id: Optional[str] = Form(None),
    url: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
) -> Dict[str, Any]:
    """
    Update slider with proper validation and type handling.
    """

    try:
        # --------------------------------------------------
        # 1️⃣ Validate & Fetch Slider
        # --------------------------------------------------
        slider_oid = validate_object_id(slider_id)
        existing_slider = await get_slider_or_404(slider_oid)

        current_time = datetime.now()

        if not any([name, type, visible is not None, course_id, url, image]):
            raise HTTPException(
                status_code=400,
                detail="At least one field must be provided for update"
            )

        update_set: Dict[str, Any] = {"updated_at": current_time}
        update_unset: Dict[str, str] = {}

        # --------------------------------------------------
        # 2️⃣ Basic Fields Update
        # --------------------------------------------------
        if name is not None:
            update_set["name"] = name

        if visible is not None:
            update_set["visible"] = visible

        # --------------------------------------------------
        # 3️⃣ Type Handling
        # --------------------------------------------------
        current_type = existing_slider.get("type", "")
        new_type = type if type is not None else current_type

        if type is not None:
            if new_type not in VALID_SLIDER_TYPES:
                raise HTTPException(
                    status_code=400,
                    detail="type must be course, redirection, or promotional"
                )

            update_set["type"] = new_type

        # --------------------------------------------------
        # 4️⃣ Type-Specific Logic
        # --------------------------------------------------

        # 🔹 Course Type
        if new_type == "course":
            if course_id:
                validated_course_id = await validate_course(course_id)
                update_set["course_id"] = validated_course_id
            elif not existing_slider.get("course_id"):
                raise HTTPException(
                    status_code=400,
                    detail="course_id is required for course type"
                )
            update_unset["url"] = ""
            update_unset["image"] = ""

        # 🔹 Redirection Type
        elif new_type == "redirection":
            has_url = url or existing_slider.get("url")
            if not has_url:
                raise HTTPException(
                    status_code=400,
                    detail="url is required for redirection type"
                )
            has_image = image or existing_slider.get("image")
            if not has_image:
                raise HTTPException(
                    status_code=400,
                    detail="image is required for redirection type"
                )
            if url:
                update_set["url"] = url
            if image:
                image_bytes = await image.read()
                upload_result = await uploadImageToTencent(image_bytes, image.filename)
                update_set["image"] = {
                    "image_url": upload_result["imageUrl"],
                    "fileId": upload_result["FileId"],
                }
            update_unset["course_id"] = ""

        # 🔹 Promotional Type
        elif new_type == "promotional":
            has_image = image or existing_slider.get("image")
            if not has_image:
                raise HTTPException(
                    status_code=400,
                    detail="image is required for promotional type"
                )
            if url:
                update_set["url"] = url
            if image:
                image_bytes = await image.read()
                upload_result = await uploadImageToTencent(image_bytes, image.filename)
                update_set["image"] = {
                    "image_url": upload_result["imageUrl"],
                    "fileId": upload_result["FileId"],
                }
            update_unset["course_id"] = ""

        # --------------------------------------------------
        # 5️⃣ Perform Update
        # --------------------------------------------------
        update_query = {"$set": update_set}
        if update_unset:
            update_query["$unset"] = update_unset

        await sliders_collection.update_one(
            {"_id": slider_oid},
            update_query
        )

        # --------------------------------------------------
        # 6️⃣ Success Response
        # --------------------------------------------------
        return {
            "status": 200,
            "message": "Slider updated successfully"
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail="Failed to update slider"
        )