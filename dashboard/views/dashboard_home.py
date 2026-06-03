
from fastapi import HTTPException, Depends, Request, Path, Query
from datetime import datetime, timedelta
from fastapi.responses import JSONResponse
import logging

from core.database import (
    courses_collection,
    sliders_collection,
    db,
    users_collection
)
from helper_function.apis_requests import get_current_user
from user.views.list_users import list_users

 
# Logger & Collections 
logger = logging.getLogger(__name__)
layout_collection = db["layout"]


# Dashboard Home API
async def get_dashboard_home(
    request: Request,
    type: str = Query("All", description="Type filter: Day, Yesterday, Week, HalfMonth, Month, Quaterly, HalfYear, Year, or All"),
    token: str = Depends(get_current_user)
):
    """
    Dashboard home data:
    - Statistics
    - Recent users
    - Top courses
    - Section layout with courses
    """
    
    try:
        match_condition = {}
        now = datetime.utcnow()

        if type == "Yesterday":
            start = datetime(now.year, now.month, now.day) - timedelta(days=1)
            end = datetime(now.year, now.month, now.day)
            match_condition["created_at"] = {"$gte": start, "$lt": end}
        elif type == "Day":
            start_of_day = datetime(now.year, now.month, now.day)
            match_condition["created_at"] = {"$gte": start_of_day, "$lt": start_of_day + timedelta(days=1)}
        # elif type == "Week":
        #     match_condition["created_at"] = {"$gte": now - timedelta(days=7), "$lte": now}
        # elif type == "HalfMonth":
        #     match_condition["created_at"] = {"$gte": now - timedelta(days=15), "$lte": now}
        elif type == "Month":
            match_condition["created_at"] = {"$gte": now - timedelta(days=30), "$lte": now}
        # elif type == "Quaterly":
        #     match_condition["created_at"] = {"$gte": now - timedelta(days=90), "$lte": now}
        # elif type == "HalfYear":
        #     match_condition["created_at"] = {"$gte": now - timedelta(days=182), "$lte": now}
        elif type == "Year":
            match_condition["created_at"] = {"$gte": now - timedelta(days=365), "$lte": now}
        elif type == "All":
            match_condition = {}
        else:
            return JSONResponse(status_code=400, content={"message": "Invalid type parameter"})

         
        # 1. USERS DATA
        total_users = await users_collection.count_documents(match_condition)

        recent_users_docs = await (
            users_collection
            .find(match_condition)
            .sort("_id", -1)
            .limit(5)
            .to_list(length=5)
        )

        recent_users = [
            {
                "id": str(doc.get("_id")),
                "name": doc.get("name"),
                "email": doc.get("email"),
                "created_at": doc.get("created_at"),
                "role": doc.get("role"),
                "profile_image": doc.get("profile_image"),
                "mobile": doc.get("mobile")
            }
            for doc in recent_users_docs if doc
        ]
         
        # 2. COURSE & SLIDER STATS 
        course_filter = {**match_condition}
        total_courses = await courses_collection.count_documents(course_filter)
        visible_courses = await courses_collection.count_documents({**course_filter, "visible": True})
        visible_sliders = await sliders_collection.count_documents({"visible": True})
   
        # 3. SECTION LAYOUT WITH COURSES      
        layouts = await layout_collection.find({"status": True}).to_list(length=None)
        section_layout = []

        for layout in layouts:
            if not layout:
                continue

            courses_with_layout = await courses_collection.find(
                {"layout_id": layout["_id"], "visible": True}
            ).to_list(length=None)

            courses_data = [
                {
                    "id": str(course.get("_id")),
                    "name": course.get("title", ""),
                    "course_image_url": (course.get("images") or {}).get("course_image_url", ""),
                    "rating": course.get("rating", 0),
                    "price": course.get("price", 0),
                    "enrolled": course.get("enrolled", 0)
                }
                for course in courses_with_layout if course
            ]
            section_layout.append({
                "title": layout.get("title", ""),
                "description": layout.get("description", ""),
                "visible": layout.get("status", True),
                "courses": courses_data
            })
        
        # 4. TOP COURSES 
        top_courses_list = await (
            courses_collection
            .find({**course_filter, "visible": True})
            .sort("_id", -1)
            .limit(5)
            .to_list(length=5)
        )

        top_courses = [
            {
                "name": course.get("title", ""),
                "course_image_url": (course.get("images") or {}).get("course_image_url", ""),
                "rating": course.get("rating", 0),
                "price": course.get("price", 0),
                "enrolled": course.get("enrolled", 0)
            }
            for course in top_courses_list if course
        ]

        # 5. DASHBOARD STATISTICS         
        dashboard_stats = {
            "total_users": total_users,
            "total_courses": total_courses,
            "visible_courses": visible_courses,
            "hidden_courses": total_courses - visible_courses,
            "total_sliders": visible_sliders,
            "total_revenue": 0
        }
        
        # 6. SUCCESS RESPONSE 
        return {
            "success": True,
            "message": "Dashboard data retrieved successfully",
            "data": {
                "statistics": dashboard_stats,
                "recent_users": recent_users,
                "top_courses": top_courses,
                "section_layout": section_layout
            }
        }
        
    # 7. EXCEPTION HANDLING
    except Exception as e:
        logger.error(f"Dashboard error: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get dashboard data: {str(e)}"
        )