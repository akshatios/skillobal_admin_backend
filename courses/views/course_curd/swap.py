from fastapi import HTTPException, Depends
from bson import ObjectId
from core.database import courses_collection, assignments_collection
from helper_function.apis_requests import get_current_user

def to_str(value):
    """Convert ObjectId or Mongo-style dict to string."""
    if isinstance(value, dict) and "$oid" in value:
        return value["$oid"]
    return str(value)

def is_assignment(value):
    """Plain string = assignment, ObjectId = video"""
    return not isinstance(value, ObjectId)


async def reorder_video(data: dict, token: str = Depends(get_current_user)):
    # -------------------- Extract Input --------------------
    course_id = data.get("course_id")
    video_id = data.get("video_id")
    assignment_id = data.get("assignment_id")
    new_index = data.get("new_index")


    # -------------------- Validations --------------------
    if new_index is None:
        raise HTTPException(status_code=400, detail="new_index is required")

    if not course_id:
        raise HTTPException(status_code=400, detail="course_id is required")

    if not video_id and not assignment_id:
        raise HTTPException(
            status_code=400,
            detail="Either video_id or assignment_id is required"
        )

    if video_id and assignment_id:
        raise HTTPException(
            status_code=400,
            detail="Only one of video_id or assignment_id allowed"
        )
    

    # -------------------- Fetch Course --------------------
    course = await courses_collection.find_one({"_id": ObjectId(course_id)})
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    videos = course.get("videos", [])
    videos_str = [to_str(v) for v in videos]

    target_id = assignment_id or video_id

    if target_id not in videos_str:
        raise HTTPException(
            status_code=404,
            detail="Item not found in videos array"
        )

    old_index = videos_str.index(target_id)

    # -------------------- Assignment Rules --------------------
    if assignment_id:
        if new_index == 0:
            raise HTTPException(
                status_code=400,
                detail="Assignment cannot be placed at index 0"
            )

        assignment = await assignments_collection.find_one(
            {"_id": ObjectId(assignment_id)}
        )
        if not assignment:
            raise HTTPException(
                status_code=404,
                detail="Assignment not found"
            )

        lecture_id = to_str(assignment.get("lecture_id"))

        if lecture_id not in videos_str:
            raise HTTPException(
                status_code=400,
                detail="Lecture not found in course videos"
            )

        lecture_index = videos_str.index(lecture_id)

        if new_index <= lecture_index:
            raise HTTPException(
                status_code=400,
                detail="Assignment must be below its lecture"
            )
        

    # -------------------- Reorder Logic --------------------
    item = videos.pop(old_index)
    videos.insert(new_index, item)

    # -------------------- Validation: No Consecutive Assignments --------------------
    for i in range(len(videos) - 1):
        if is_assignment(videos[i]) and is_assignment(videos[i + 1]):
            raise HTTPException(
                status_code=400,
                detail="Two assignments cannot be consecutive"
            )

    # -------------------- Update Database --------------------
    await courses_collection.update_one(
        {"_id": ObjectId(course_id)},
        {"$set": {"videos": videos}}
    )

    # -------------------- Response --------------------
    return {
        "status": "success",
        "message": "Reordered successfully"
    }
