# =========================
# Imports
# =========================
from fastapi import Request, Depends, Query
from fastapi.responses import JSONResponse
from typing import Optional
from datetime import datetime, timedelta
from bson import ObjectId

from core.database import users_collection, courses_collection
from helper_function.apis_requests import get_current_user


# =========================
# List Users API
# =========================
async def list_users(
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    role: Optional[str] = Query(None, description="Filter by role: Instructor, Learner"),
    sort: Optional[str] = Query(None, description="today, yesterday, week, month, year"),
    search: Optional[str] = Query(None, description="Search by id, name, or email"),
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="YYYY-MM-DD"),
    token: str = Depends(get_current_user)
):

    try:
        # ============================
        # Pagination
        # ============================
        skip = (page - 1) * limit
        
        # ============================
        # Build Filter Query
        # ============================
        filter_query = {}
        
        # Role Filter (case insensitive)
        if role:
            filter_query["role"] = role

        # =========================
        # Search Filter
        # =========================
        if search:
            search = search.strip()
            or_conditions = [
                {"name": {"$regex": search, "$options": "i"}},
                {"email": {"$regex": search, "$options": "i"}},
            ]
            filter_query["$or"] = or_conditions
            
        # =========================
        # 3. Date Filters
        # =========================
        if sort or (start_date and end_date):
            now = datetime.now()

            if sort == "today":
                start = now.replace(hour=0, minute=0, second=0, microsecond=0)
                filter_query["created_at"] = {"$gte": start, "$lt": start + timedelta(days=1)}

            elif sort == "yesterday":
                start = (now - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
                filter_query["created_at"] = {"$gte": start, "$lt": start + timedelta(days=1)}

            elif sort == "week":
                filter_query["created_at"] = {"$gte": now - timedelta(days=7)}

            elif sort == "month":
                filter_query["created_at"] = {"$gte": now - timedelta(days=30)}

            elif sort == "year":
                filter_query["created_at"] = {"$gte": now - timedelta(days=365)}

            elif start_date and end_date:
                start_dt = datetime.strptime(start_date, "%Y-%m-%d")
                end_dt = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
                filter_query["created_at"] = {"$gte": start_dt, "$lt": end_dt}


        # =========================
        # 4. Counts & Statistics
        # =========================
        filtered_count = await users_collection.count_documents(filter_query)
        total_all_users = await users_collection.count_documents({})

        
        # Role counts (case variations)
        total_learner_role = sum([
            await users_collection.count_documents({"role": r})
            for r in ["Learner", "learner", "LEARNER"]
        ])

        total_instructors = sum([
            await users_collection.count_documents({"role": r})
            for r in ["Instructor", "instructor", "INSTRUCTOR"]
        ])

        distinct_roles = await users_collection.distinct("role")
        total_roles = len(distinct_roles)
        
        # =========================
        # 5. Fetch Paginated Users
        # =========================
        docs = await (
            users_collection
            .find(filter_query)
            .sort("_id", -1)
            .skip(skip)
            .limit(limit)
            .to_list(length=limit)
        )

        data = [
            {
                "id": str(doc.get("_id")),
                "name": doc.get("name"),
                "email": doc.get("email"),
                "created_at": doc.get("created_at"),
                "role": doc.get("role"),
                "profile_image": doc.get("profile_image"),
                "mobile": doc.get("mobile")
            }
            for doc in docs if doc
        ]

        # =========================
        # 6. Active Course Count
        # =========================
        active_courses = await courses_collection.count_documents({"visible": True})


        # =========================
        # 7. Success Response
        # =========================
        return {
            "success": True,
            "message": "Learners & Instructors retrieved successfully",
            "total": filtered_count,
            "page": page,
            "limit": limit,
            "statistics": {
                "total": total_all_users,
                "totalLearners": total_learner_role,
                "totalInstructors": total_instructors,
                "totalRoles": total_roles
            },
            "data": data
        }


    # =========================
    # 8. Exception Handling
    # =========================
    except Exception as err:
        return JSONResponse(
            {"message": "Something went wrong", "error": str(err)},
            status_code=500
        )