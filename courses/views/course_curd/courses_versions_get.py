from fastapi import Depends
from core.database import courses_versions_collection
from helper_function.apis_requests import get_current_user
from bson import ObjectId

async def courses_versions_get(
    course_id: str,
    token: str = Depends(get_current_user),
    page: int = 1,
    limit: int = 10
):
    """Get courses versions data with pagination"""
    try:
        skip = (page - 1) * limit
        
        query = {
            "course_id": ObjectId(course_id),
            "status": {"$nin": ["successful", "Successful"]},
            "visible": True
        }
        
        total_count = await courses_versions_collection.count_documents(query)
        
        cursor = courses_versions_collection.find(query).sort("_id", -1).skip(skip).limit(limit)
        versions = await cursor.to_list(length=None)
        
        def convert_objectid(obj):
            if isinstance(obj, ObjectId):
                return str(obj)
            elif isinstance(obj, dict):
                return {k: convert_objectid(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_objectid(item) for item in obj]
            return obj
        
        versions_list = [convert_objectid(version) for version in versions]
        
        total_pages = (total_count + limit - 1) // limit
        
        return {
            "success": True,
            "message": f"Retrieved {len(versions_list)} courses versions successfully",
            "data": versions_list,
            "pagination": {
                "current_page": page,
                "total_pages": total_pages,
                "total_count": total_count,
                "limit": limit
            }
        }
        
    except Exception as e:
        return {
            "success": False,
            "message": f"Error: {str(e)}"
        }
