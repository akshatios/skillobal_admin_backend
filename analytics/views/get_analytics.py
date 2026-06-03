from datetime import datetime, timezone
from fastapi import Depends, HTTPException
from core.database import courses_collection, users_collection
from helper_function.apis_requests import get_current_user


def calc_hike(current: float, last: float) -> float:
    if last == 0:
        return 100.0 if current > 0 else 0.0
    return round(((current - last) / last) * 100, 2)


async def get_analytics(token: str = Depends(get_current_user)):
    try:
        now = datetime.now(timezone.utc)

        # Current month range
        curr_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)

        # Last month range
        if now.month == 1:
            last_start = datetime(now.year - 1, 12, 1, tzinfo=timezone.utc)
        else:
            last_start = datetime(now.year, now.month - 1, 1, tzinfo=timezone.utc)
        last_end = curr_start

        # --------------------------------------------------
        # Totals
        # --------------------------------------------------
        total_students = await users_collection.count_documents({"role": "Learner"})
        total_instructors = await users_collection.count_documents({"role": "Instructor"})
        total_courses = await courses_collection.count_documents({})

        price_agg = await courses_collection.aggregate([
            {"$group": {"_id": None, "total": {"$sum": "$price"}}}
        ]).to_list(length=1)
        total_revenue = price_agg[0]["total"] if price_agg else 0

        # --------------------------------------------------
        # Current Month Counts
        # --------------------------------------------------
        curr_students = await users_collection.count_documents({"role": "Learner", "created_at": {"$gte": curr_start}})
        curr_instructors = await users_collection.count_documents({"role": "Instructor", "created_at": {"$gte": curr_start}})
        curr_courses = await courses_collection.count_documents({"created_at": {"$gte": curr_start}})

        curr_rev_agg = await courses_collection.aggregate([
            {"$match": {"created_at": {"$gte": curr_start}}},
            {"$group": {"_id": None, "total": {"$sum": "$price"}}}
        ]).to_list(length=1)
        curr_revenue = curr_rev_agg[0]["total"] if curr_rev_agg else 0

        # --------------------------------------------------
        # Last Month Counts
        # --------------------------------------------------
        last_students = await users_collection.count_documents({"role": "Learner", "created_at": {"$gte": last_start, "$lt": last_end}})
        last_instructors = await users_collection.count_documents({"role": "Instructor", "created_at": {"$gte": last_start, "$lt": last_end}})
        last_courses = await courses_collection.count_documents({"created_at": {"$gte": last_start, "$lt": last_end}})

        last_rev_agg = await courses_collection.aggregate([
            {"$match": {"created_at": {"$gte": last_start, "$lt": last_end}}},
            {"$group": {"_id": None, "total": {"$sum": "$price"}}}
        ]).to_list(length=1)
        last_revenue = last_rev_agg[0]["total"] if last_rev_agg else 0

        return {
            "success": True,
            "message": "Analytics retrieved successfully",
            "data": {
                "total_students": total_students,
                "total_instructors": total_instructors,
                "total_revenue": total_revenue,
                "total_courses": total_courses,
                "students_percentage": calc_hike(curr_students, last_students),
                "instructors_percentage": calc_hike(curr_instructors, last_instructors),
                "revenue_percentage": calc_hike(curr_revenue, last_revenue),
                "courses_percentage": calc_hike(curr_courses, last_courses),
            }
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Something went wrong: {str(e)}")
