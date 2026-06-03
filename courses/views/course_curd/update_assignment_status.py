from fastapi import HTTPException, Depends
from bson import ObjectId
from core.database import courses_collection, courses_videos_collection
from helper_function.apis_requests import get_current_user

async def update_assignment_status(token: str = Depends(get_current_user)):
    """Update assignment status based on 'assignment' ObjectId field in courses_videos collection"""
    try:
        updated_videos = 0
        result = await courses_videos_collection.update_many(
            {"assignment": {"$exists": False}},
            {"$unset": {"is_assignment": ""}}
        )
        updated_videos = result.modified_count
        
        return {
            "success": True,
            "message": f"Updated assignment status for {updated_videos} videos",
            "updated_videos": updated_videos
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))