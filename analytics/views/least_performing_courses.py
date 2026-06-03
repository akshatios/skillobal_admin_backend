from fastapi import Depends, HTTPException
from core.database import courses_collection
from helper_function.apis_requests import get_current_user


async def get_least_performing_courses(token: str = Depends(get_current_user)):
    try:
        cursor = courses_collection.find(
            {},
            {"_id": 1, "title": 1, "rating": 1, "price": 1, "images": 1}
        ).sort("rating", 1).limit(10)

        courses = await cursor.to_list(length=10)

        data = [
            {
                "_id": str(c.get("_id")),
                "title": c.get("title", ""),
                "rating": c.get("rating", 0)
            }
            for c in courses
        ]
    
        return {
            "success": True,
            "message": f"Least {len(data)} performing courses retrieved successfully",
            "data": data
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Something went wrong: {str(e)}")
