# =========================
# Imports
# =========================
from fastapi import Form, File, UploadFile, Depends
from fastapi.responses import JSONResponse
from bson import ObjectId
from datetime import datetime
from typing import Optional

from core.database import categories_collection
from helper_function.image_upload import upload_image_to_tencent
from helper_function.video_upload import delete_from_tencent_vod
from helper_function.apis_requests import get_current_user


# =========================
# Update Category API
# =========================
async def update_category(
    category_id: str,
    token: str = Depends(get_current_user),
    name: Optional[str] = Form(None),
    category_image: Optional[UploadFile] = File(None),
    status: Optional[bool] = Form(None)
):
    """
    Update category (name, image, status are optional)
    """

    try:
        # =========================
        # 1. Validate Category ID
        # =========================
        if not ObjectId.is_valid(category_id):
            return JSONResponse(
                {"message": "Invalid category ID format"},
                status_code=400
            )

        # =========================
        # 2. Check Category Exists
        # =========================
        existing_category = await categories_collection.find_one(
            {"_id": ObjectId(category_id)}
        )

        if not existing_category:
            return JSONResponse(
                {"message": "Category not found"},
                status_code=404
            )
        
        # =========================
        # 3. Check Update Payload
        # =========================
        if not name and not category_image and status is None:
            return JSONResponse(
                {"message": "No data provided for update"},
                status_code=400
            )        

        # =========================
        # 4. Prepare Update Object
        # =========================
        update_data = {"updatedAt": datetime.now()}
        old_image_file_id = None
        

        # =========================
        # 5. Update Name (if provided)
        # =========================
        if name:
            name_exists = await categories_collection.find_one({
                "name": name,
                "_id": {"$ne": ObjectId(category_id)}
            })

            if name_exists:
                return JSONResponse(
                    {"message": "Category with this name already exists"},
                    status_code=400
                )

            update_data["name"] = name

        
        # =========================
        # 6. Update Status (if provided)
        # =========================
        if status is not None:
            update_data["status"] = status
        

        # =========================
        # 7. Update Image (if provided)
        # =========================
        if category_image:
            # Store old image fileId
            if existing_category.get("image"):
                old_image_file_id = existing_category["image"].get("fileId")

            # Upload new image
            image_content = await category_image.read()
            image_result = await upload_image_to_tencent(
                image_content,
                category_image.filename
            )

            update_data["image"] = {
                "fileId": image_result["file_id"],
                "image_url": image_result["image_url"]
            }
        

        # =========================
        # 8. Update Database
        # =========================
        result = await categories_collection.update_one(
            {"_id": ObjectId(category_id)},
            {"$set": update_data}
        )

        if result.matched_count == 0:
            return JSONResponse(
                {"message": "Category not found"},
                status_code=404
            )
        
        # Delete old image from Tencent Cloud if new image was uploaded
        deleted_from_tencent = False
        if old_image_file_id and category_image:
            deleted_from_tencent = await delete_from_tencent_vod(old_image_file_id)
        
        # =========================
        # 10. Prepare Response (only changed fields)
        # =========================
        response_data = {}

        if name and existing_category.get("name") != name:
            response_data["name"] = name

        if status is not None and existing_category.get("status") != status:
            response_data["status"] = status

        if category_image:
            response_data["image_url"] = update_data["image"]["image_url"]

        
        # =========================
        # 11. Check No Changes
        # =========================
        if not response_data:
            return JSONResponse(
                {"message": "No changes detected. Provide different values to update."},
                status_code=400
            )
               

        # =========================
        # 12. Success Response
        # =========================
        return {
            "success": True,
            "message": "Category updated successfully",
            # "data": response_data
        }
        
    # =========================
    # 13. Exception Handling
    # =========================
    except Exception as e:
        return JSONResponse(
            {"message": f"Internal server error: {str(e)}"},
            status_code=500
        )