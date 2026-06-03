# =========================
# Imports
# =========================
from bson import ObjectId
from fastapi import Query, Depends

from core.database import db
from helper_function.apis_requests import get_current_user


# =========================
# Collections
# =========================
users_collection = db["users"]
categories_collection = db["categories"]


# =========================
# Utility: Convert ObjectId
# =========================
def convert_objectid(obj):
    """
    Recursively convert ObjectId to string
    """
    if isinstance(obj, ObjectId):
        return str(obj)

    if isinstance(obj, dict):
        return {k: convert_objectid(v) for k, v in obj.items()}

    if isinstance(obj, list):
        return [convert_objectid(item) for item in obj]

    return obj


# =========================
# Get Specific User Details API
# =========================
async def get_specific_user_details(
    id: str = Query(...),
    token: str = Depends(get_current_user)
):
    """
    Retrieve single user details with selected category info
    """

    try:
        # =========================
        # 1. Validate User ID
        # =========================
        if not ObjectId.is_valid(id):
            return {
                "success": False,
                "message": "Invalid user ID"
            }
        

        # =========================
        # 2. Fetch User
        # =========================
        user = await users_collection.find_one({"_id": ObjectId(id)})

        if not user:
            return {
                "success": False,
                "message": "User not found"
            }


        # =========================
        # 3. Populate Selected Categories
        # =========================
        selected_categories = user.get("selected_categories")

        if selected_categories:
            # Normalize to list
            category_ids = (
                selected_categories
                if isinstance(selected_categories, list)
                else [selected_categories]
            )

            category_object_ids = [
                ObjectId(cat_id)
                for cat_id in category_ids
                if ObjectId.is_valid(str(cat_id))
            ]

            categories = await categories_collection.find(
                {"_id": {"$in": category_object_ids}}
            ).to_list(length=None)

            # Replace IDs with category details
            user["selected_categories"] = [
                {
                    "id": str(category.get("_id")),
                    "name": category.get("name", "")
                }
                for category in categories if category
            ]


        # =========================
        # 4. Convert ObjectIds
        # =========================
        user = convert_objectid(user)

        # Rename _id → id
        user["id"] = user.pop("_id")


        # =========================
        # 5. Success Response
        # =========================
        return {
            "success": True,
            "data": user
        }
        
        
    # =========================
    # 6. Exception Handling
    # =========================
    except Exception as e:
        return {
            "success": False,
            "message": str(e)
        }