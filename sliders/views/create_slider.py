from typing import Optional, Dict, Any
from fastapi import Depends, HTTPException, Form, UploadFile, File
from bson import ObjectId
from datetime import datetime

from core.database import courses_collection, sliders_collection
from helper_function.apis_requests import get_current_user
from helper_function.image_upload import uploadImageToTencent


# ==========================================================
# 🔹 Constants
# ==========================================================

VALID_SLIDER_TYPES = {"course", "redirection", "promotional"}


# ==========================================================
# 🔹 Utility Functions
# ==========================================================

async def validate_unique_slider(name: str) -> None:
    """Ensure slider name is unique."""
    existing = await sliders_collection.find_one({"name": name})
    if existing:
        raise HTTPException(
            status_code=400,
            detail="Slider with this name already exists"
        )


def validate_slider_type(slider_type: str) -> None:
    """Validate slider type."""
    if slider_type not in VALID_SLIDER_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Type must be course, redirection, or promotional"
        )


async def validate_course(course_id: str) -> ObjectId:
    """Validate course ID and ensure course exists."""
    if not ObjectId.is_valid(course_id):
        raise HTTPException(status_code=400, detail="Invalid course_id format")

    course = await courses_collection.find_one({"_id": ObjectId(course_id)})
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    if not course.get("visible", False):
        raise HTTPException(
            status_code=400,
            detail="This course is currently not available to view"
        )

    return ObjectId(course_id)



# ==========================================================
# 🔹 Main Controller
# ==========================================================

async def create_slider(
    token: str = Depends(get_current_user),
    name: str = Form(...),
    type: str = Form(...),  # course, redirection, promotional
    visible: bool = Form(...),
    course_id: Optional[str] = Form(None),
    url: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
) -> Dict[str, Any]:
    """
    Create a new slider.
    Supported types:
    - course
    - redirection
    - promotional
    """

    try:
        # --------------------------------------------------
        # 1️⃣ Basic Validations
        # --------------------------------------------------
        await validate_unique_slider(name)
        validate_slider_type(type)

        current_time = datetime.now()

        slider_data: Dict[str, Any] = {
            "name": name,
            "type": type,
            "visible": visible,
            "created_at": current_time
        }

        # --------------------------------------------------
        # 2️⃣ Type-Based Processing
        # --------------------------------------------------

        # 🔹 Course Type
        if type == "course":
            if not course_id:
                raise HTTPException(
                    status_code=400,
                    detail="course_id is required for course type"
                )
            validated_course_id = await validate_course(course_id)
            slider_data["course_id"] = validated_course_id

        # 🔹 Redirection Type
        elif type == "redirection":
            if not url:
                raise HTTPException(
                    status_code=400,
                    detail="url is required for redirection type"
                )
            if not image:
                raise HTTPException(
                    status_code=400,
                    detail="image is required for redirection type"
                )
            slider_data["url"] = url
            image_bytes = await image.read()
            upload_result = await uploadImageToTencent(image_bytes, image.filename)
            slider_data["image"] = {
                "image_url": upload_result["imageUrl"],
                "fileId": upload_result["FileId"],
            }

        # 🔹 Promotional Type
        elif type == "promotional":
            if not image:
                raise HTTPException(
                    status_code=400,
                    detail="image is required for promotional type"
                )
            if url:
                slider_data["url"] = url
            image_bytes = await image.read()
            upload_result = await uploadImageToTencent(image_bytes, image.filename)
            slider_data["image"] = {
                "image_url": upload_result["imageUrl"],
                "fileId": upload_result["FileId"],
            }

        # --------------------------------------------------
        # 3️⃣ Insert Slider
        # --------------------------------------------------
        result = await sliders_collection.insert_one(slider_data)

        # --------------------------------------------------
        # 4️⃣ Build Response
        # --------------------------------------------------
        response_data = {
            "_id": str(result.inserted_id),
            "name": name,
            "type": type,
            "visible": visible
        }

        if type == "course":
            response_data["course_id"] = course_id

        return {
            "status": 201,
            "message": "Slider created successfully"
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail="Failed to create slider"
        )