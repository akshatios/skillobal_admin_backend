from fastapi import HTTPException, Depends, Response
from typing import Optional
from bson import ObjectId
from core.database import courses_collection
from helper_function.apis_requests import get_current_user

async def get_filtered_course_list(
    response: Response,
    token: str = Depends(get_current_user),
    category_id: Optional[str] = None,
    language_id: Optional[str] = None,
    slider_id: Optional[str] = None,
    layout_id: Optional[str] = None,
    course_id: Optional[str] = None
):
    """Get filtered course list with visible=true only"""
    try:
        # Build filter query
        filter_query = {"visible": True}
        
        # Validate and add filters
        for param, val in [("category_id", category_id), ("language_id", language_id), ("slider_id", slider_id), ("layout_id", layout_id), ("course_id", course_id)]:
            if val:
                if not ObjectId.is_valid(val):
                    raise HTTPException(status_code=400, detail={"success": False, "message": "Invalid filter parameters"})
                key = "_id" if param == "course_id" else param
                filter_query[key] = ObjectId(val)

        # Fetch filtered courses
        courses_cursor = courses_collection.find(filter_query).sort("created_at", -1)
        courses = await courses_cursor.to_list(length=None)
        
        if not courses:
            raise HTTPException(status_code=404, detail={"success": False, "message": "No courses found for given filters"})
        
        # Format response
        courses_list = []
        for course in courses:
            course_data = {
                "id": str(course["_id"]),
                "title": course.get("title", ""),
                "course_image_url": course.get("images", {}).get("course_image_url", "") if course.get("images") else "",
                "visible": course.get("visible", True)
            }
            courses_list.append(course_data)
        
        return {
            "success": True,
            "message": "Filtered course list fetched successfully",
            "data": courses_list
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail={"success": False, "message": "Something went wrong while fetching filtered courses"})
