from typing import Optional, Dict, Any, List
from fastapi import Depends, HTTPException, Query
from core.database import courses_collection, users_collection
from helper_function.apis_requests import get_current_user


async def get_courses_list(
    token: str = Depends(get_current_user),
    page: int = Query(1, ge=1, description="Page number (minimum 1)"),
    limit: int = Query(10, ge=1, le=100, description="Number of items per page"),
    search: Optional[str] = Query(None, description="Search by course name title or description, skill or category"),
    visible: Optional[bool] = Query(None, description="Filter by visibility"),
) -> Dict[str, Any]:
    """
    Retrieve paginated list of courses with optional search and visibility filter.
    Results are sorted by latest inserted first.
    """

    try:
        # --------------------------------------------------
        # 1️⃣ Pagination Setup
        # --------------------------------------------------
        skip: int = (page - 1) * limit

        # --------------------------------------------------
        # 2️⃣ Build Query Filter
        # --------------------------------------------------    
        query: Dict[str, Any] = {}

        if search and search.strip() != "":
            query["$or"] = [
                {"title": {"$regex": search, "$options": "i"}},
                {"description": {"$regex": search, "$options": "i"}},
                {"skills": {"$regex": search, "$options": "i"}},
                {"category": {"$regex": search, "$options": "i"}}
            ]

        if visible is not None:
            query["visible"] = visible

        # --------------------------------------------------
        # 3️⃣ Fetch Data from Database
        # --------------------------------------------------
        total_courses: int = await courses_collection.count_documents(query)
        total_students: int = await users_collection.count_documents({"role": "Learner"})

        price_agg = await courses_collection.aggregate([
            {"$group": {"_id": None, "total": {"$sum": "$price"}}}
        ]).to_list(length=1)
        total_value = price_agg[0]["total"] if price_agg else 0

        rating_agg = await courses_collection.aggregate([
            {"$group": {"_id": None, "avg": {"$avg": "$rating"}}}
        ]).to_list(length=1)
        total_rating = round(rating_agg[0]["avg"], 2) if rating_agg else 0

        cursor = (
            courses_collection
            .find(query)
            .sort("_id", -1)
            .skip(skip)
            .limit(limit)
        )

        courses = await cursor.to_list(length=limit)

        # --------------------------------------------------
        # 4️⃣ Format Course Data
        # --------------------------------------------------
        formatted_courses: List[Dict[str, Any]] = []

        for course in courses:
            course_data: Dict[str, Any] = {
                "_id": str(course.get("_id")),
                "title": course.get("title", ""),
                "description": course.get("description", ""),
                "enrolled": 0,
                "rating": course.get("rating", 0),
                "skills": course.get("skills", []),
                "price": course.get("price", 0),
                "visible": course.get("visible", False),
                "intro_video": (
                    course.get("intro_videos", {}).get("videoUrl", "")
                    if course.get("intro_videos")
                    else ""
                ),
                "image_url": (
                    course.get("images", {}).get("course_image_url", "")
                    if course.get("images")
                    else ""
                ),
            }

            # Optional fields
            if "status" in course:
                course_data["status"] = course["status"]

            if "status_message" in course:
                course_data["status_message"] = course["status_message"]

            formatted_courses.append(course_data)

        # --------------------------------------------------
        # 5️⃣ Pagination Calculation
        # --------------------------------------------------
        total_pages: int = (total_courses + limit - 1) // limit

        # --------------------------------------------------
        # 6️⃣ Return Response
        # --------------------------------------------------
        return {
            "success": True,
            "message": f"Retrieved {len(formatted_courses)} courses successfully",
            "data": formatted_courses,
            "total_students": total_students,
            "total_value": total_value,
            "total_rating": total_rating,
            "pagination": {
                "current_page": page,
                "total_pages": total_pages,
                "total_courses": total_courses,
                "limit": limit,
            },
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Something went wrong while fetching courses: {str(e)}"
        )