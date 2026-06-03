# =========================
# Imports
# =========================
from fastapi import Form, File, UploadFile, Depends
from fastapi.responses import JSONResponse
from datetime import datetime
from typing import Optional

from bson import ObjectId
from core.database import categories_collection
from helper_function.image_upload import upload_image_to_tencent
from helper_function.apis_requests import get_current_user


# =========================
# Create Category API
# =========================
async def create_category(
    token: str = Depends(get_current_user),
    name: Optional[str] = Form(None),
    category_image: Optional[UploadFile] = File(None),
    status: Optional[bool] = Form(None)
):
    """
    Create new category with image upload to Tencent cloud
    """

    try:
        # =========================
        # 1. Validate Required Fields
        # =========================
        if not name:
            return JSONResponse(
                {"message": "Name field is required"},
                status_code=400
            )

        if not category_image:
            return JSONResponse(
                {"message": "Category image field is required"},
                status_code=400
            )

        # Default status
        if status is None:
            status = True
        

        # =========================
        # 2. Check Duplicate Category
        # =========================
        existing_category = await categories_collection.find_one({"name": name})
        if existing_category:
            return JSONResponse(
                {"message": "Category with this name already exists"},
                status_code=400
            )


        # =========================
        # 3. Upload Image to Tencent
        # =========================
        image_content = await category_image.read()
        image_result = await upload_image_to_tencent(
            image_content,
            category_image.filename
        )

        image_obj = {
            "fileId": image_result["file_id"],
            "image_url": image_result["image_url"]
        }
        
        # =========================
        # 4. Create Category Object
        # =========================
        current_time = datetime.now()

        new_category = {
            "name": name,
            "image": image_obj,
            "status": status,
            "createdAt": current_time
        }
        
        # =========================
        # 5. Insert into Database
        # =========================
        result = await categories_collection.insert_one(new_category)

    
        # Format response data
        new_category["_id"] = str(result.inserted_id)
        new_category["createdAt"] = new_category["createdAt"].isoformat()
        
        # =========================
        # 6. Return Success Response
        # =========================
        return {
            "success": True,
            "message": "Category created successfully",
            # "data": new_category   # Uncomment if you want response data
        }
        
    # =========================
    # 7. Exception Handling
    # =========================
    except Exception as e:
        return JSONResponse(
            {"message": f"Internal server error: {str(e)}"},
            status_code=500
        )