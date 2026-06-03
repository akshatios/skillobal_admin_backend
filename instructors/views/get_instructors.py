# =========================
# Imports
# =========================
from fastapi import HTTPException, Depends, Query
from bson import ObjectId

from core.database import users_collection, courses_collection
from helper_function.apis_requests import get_current_user

# =========================
# Get All Instructors API
# =========================
async def get_all_instructors(
    token: str = Depends(get_current_user),
    page: int = 1,
    limit: int = 10,
    search: str = Query(None, description="Search by name or email")
):
    """
    Retrieve paginated instructors with their courses
    """
 
    try:
        # =========================
        # 1. Pagination Setup
        # =========================
        skip = (page - 1) * limit


        # =========================
        # 2. Count Total Instructors
        # =========================
        query = {"role": "Instructor"}
        if search and search.strip() != "":
            query["$or"] = [
                {"name": {"$regex": search, "$options": "i"}},
                {"email": {"$regex": search, "$options": "i"}}
            ]

        total_instructors = await users_collection.count_documents(query)


        # =========================
        # 3. Fetch Paginated Instructors
        # =========================
        docs = await (
            users_collection
            .find(query)
            .skip(skip)
            .limit(limit)
            .to_list(length=limit)
        )

        instructors = []
        

        # =========================
        # 4. Attach Courses to Each Instructor
        # =========================
        for doc in docs:
            if not doc:
                continue

            instructor_id = str(doc.get("_id"))

            courses = await courses_collection.find({
                "instructor_id": ObjectId(instructor_id)
            }).to_list(length=None)

            course_details = [
                {
                    "course_id": str(course.get("_id")),
                    "title": course.get("title"),
                    "description": course.get("description"),
                    "visible": course.get("visible"),
                    "status": course.get("status"),
                    "status_message": course.get("status_message")
                }
                for course in courses if course
            ]
            
            # Instructor object
            instructors.append({
                "id": instructor_id,
                "name": doc.get("name"),
                "profile_image": doc.get("profile_image"),
                "email": doc.get("email"),
                "mobile": doc.get("mobile"),
                "created_at": doc.get("created_at"),
                "courses": course_details
            })
        
        # =========================
        # 5. Pagination Meta
        # =========================
        total_pages = (total_instructors + limit - 1) // limit

        
        pagination = {
            "current_page": page,
            "total_pages": total_pages,
            "total_instructors": total_instructors,
            "limit": limit,
            "has_next": page < total_pages,
            "has_prev": page > 1
        }


        # =========================
        # 6. Success Response
        # =========================
        return {
            "status": 200,
            "message": "Instructors retrieved successfully",
            "data": instructors,
            "pagination": pagination
        }
        
    # =========================
    # 7. Exception Handling
    # =========================
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )