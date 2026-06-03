from core.database import courses_collection, courses_videos_collection
from bson import ObjectId

async def update_assignment_status_for_course(course_id: str):
    """
    No-op: is_assignment logic is now derived from 'assignment' field (ObjectId) on the video document.
    """
    return True

async def auto_update_assignment_status():
    """
    Check all courses and update is_assignment field automatically
    Call this function periodically or after any course update
    """
    try:
        # Get all courses
        courses = await courses_collection.find({}).to_list(None)
        
        for course in courses:
            course_id = str(course["_id"])
            await update_assignment_status_for_course(course_id)
        
        return True
        
    except Exception as e:
        print(f"Error in auto update: {e}")
        return False