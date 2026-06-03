from fastapi import Depends
from fastapi.responses import JSONResponse
from bson import ObjectId
from core.database import languages_collection, courses_collection
from helper_function.apis_requests import get_current_user

async def delete_language(
    language_id: str,
    token: str = Depends(get_current_user)
):
    
    try:
        if not ObjectId.is_valid(language_id):
            return JSONResponse({"message": "Invalid language ID format"}, status_code=400)
        
        # Check if language exists
        language = await languages_collection.find_one({"_id": ObjectId(language_id)})
        if not language:
            return JSONResponse({"message": "Language not found"}, status_code=404)
         
        # Remove language from all courses (cascade update)
        courses_updated = await courses_collection.update_many(
            {"language_id": ObjectId(language_id)},
            {"$pull": {"language_id": ObjectId(language_id)}}
        )
        
        courses_affected = courses_updated.modified_count
        
        # Delete language from database
        await languages_collection.delete_one({"_id": ObjectId(language_id)})
        
        return {
            "success": True,
            "message": "Language deleted successfully",
        }
        
    except Exception as e:
        return JSONResponse({"message": f"Internal server error: {str(e)}"}, status_code=500)