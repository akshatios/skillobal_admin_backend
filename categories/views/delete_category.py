
# =========================
from fastapi import HTTPException, Depends
from bson import ObjectId

from core.database import categories_collection, courses_collection
from helper_function.video_upload import delete_from_tencent_vod
from helper_function.apis_requests import get_current_user


# =========================
# Delete Category API
# =========================
async def delete_category(
    category_id: str,
    token: str = Depends(get_current_user)
):
    
    """
    Delete category and its image from Tencent Cloud
    """

    try:
        # =========================
        # 1. Validate Category ID
        # =========================
        if not ObjectId.is_valid(category_id):
            raise HTTPException(
                status_code=400,
                detail={"message": "Invalid category ID format. Please provide a valid ID."}
            )


        # =========================
        # 2. Check Category Exists
        # =========================
        category = await categories_collection.find_one(
            {"_id": ObjectId(category_id)}
        )

        if not category:
            raise HTTPException(
                status_code=404,
                detail={"message": "Category not found"}
            )  


        # =========================
        # 3. Cascade Update Courses
        # =========================
        await courses_collection.update_many(
            {"category_id": ObjectId(category_id)},
            {"$pull": {"category_id": ObjectId(category_id)}}
        )
        

        # =========================
        # 4. Delete Image from Tencent
        # =========================
        image_file_id = None

        if category.get("image"):
            image_file_id = category["image"].get("fileId")

        if image_file_id:
            try:
                await delete_from_tencent_vod(image_file_id)
            except Exception:
                # Prevent failure if image deletion fails
                pass
        

        # =========================
        # 5. Delete Category from DB
        # =========================
        await categories_collection.delete_one(
            {"_id": ObjectId(category_id)}
        )


        # =========================
        # 6. Success Response
        # =========================
        return {
            "success": True,
            "message": "Category deleted successfully"
        }

        
    # =========================
    # 7. Exception Handling
    # =========================
    except HTTPException as http_err:
        raise http_err

    except Exception:
        raise HTTPException(
            status_code=500,
            detail={"message": "Failed to delete category. Please try again later."}
        )