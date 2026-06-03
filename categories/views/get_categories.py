# =========================
# Imports
# =========================
from fastapi import HTTPException, Depends
from core.database import categories_collection
from helper_function.apis_requests import get_current_user


# =========================
# Get All Categories API
# =========================
async def get_all_categories(
    token: str = Depends(get_current_user)
):
    """
    Retrieve all categories
    """

    try:
        # =========================
        # 1. Fetch Categories from DB
        # =========================
        docs = await categories_collection.find({}).to_list(length=10000)

        # =========================
        # 2. Transform Response Data
        # =========================
        categories = []

        for doc in docs:
            category = {
                "id": str(doc.get("_id")),
                "category_name": doc.get("name"),
                "image": doc.get("image") or doc.get("image_url"),
                "status": doc.get("status", True)
            }
            categories.append(category)

        # =========================
        # 3. Return Success Response
        # =========================
        return {
            "success": True,
            "message": "Categories retrieved successfully",
            "data": {
                "total_categories": len(categories),
                "categories": categories
            }
        }


    # =========================
    # 4. Exception Handling
    # =========================
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )