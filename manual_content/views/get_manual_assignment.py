from fastapi import Depends, Path
from fastapi.responses import JSONResponse
from bson import ObjectId
from core.database import assignments_collection, db
from helper_function.apis_requests import get_current_user

questions_collection = db["questions"]

async def _fetch_and_format_assignment(assignment):
    cumulative_questions = assignment.get("cumulative_questions", {})
    result_questions = {}
    for difficulty in ["easy_difficult_questions", "medium_difficult_questions", "hard_difficult_questions"]:
        question_ids = cumulative_questions.get(difficulty, [])
        questions = []
        async for q in questions_collection.find({"_id": {"$in": question_ids}}):
            q["_id"] = str(q["_id"])
            q["assignment_id"] = str(q["assignment_id"])
            q["course_id"] = str(q["course_id"])
            q["lecture_id"] = str(q["lecture_id"])
            questions.append(q)
        result_questions[difficulty] = questions
    return {
        "_id": str(assignment["_id"]),
        "lecture_id": str(assignment["lecture_id"]),
        "course_id": str(assignment["course_id"]),
        "is_manual": assignment.get("is_manual", False),
        "cumulative_questions": result_questions
    }

async def get_manual_content(
    assignment_id: str = Path(...),
    token: str = Depends(get_current_user)
):
    try:
        if not ObjectId.is_valid(assignment_id):
            return JSONResponse(content={"message": "Invalid assignment ID format"}, status_code=400)

        assignment = await assignments_collection.find_one({"_id": ObjectId(assignment_id)})
        if not assignment:
            return JSONResponse(content={"message": "No assignment found", "assignment_id": assignment_id}, status_code=404)

        return JSONResponse(
            content={"message": "Assignment retrieved successfully", "assignment": await _fetch_and_format_assignment(assignment)},
            status_code=200
        )
    except Exception as e:
        return JSONResponse(content={"message": f"Failed to get assignment: {str(e)}"}, status_code=500)

async def get_assignment_by_video(
    video_id: str = Path(...),
    token: str = Depends(get_current_user)
):
    try:
        if not ObjectId.is_valid(video_id):
            return JSONResponse(content={"message": "Invalid video ID format"}, status_code=400)

        assignment = await assignments_collection.find_one({"lecture_id": ObjectId(video_id)})
        if not assignment:
            return JSONResponse(content={"message": "No assignment found for this video", "video_id": video_id}, status_code=404)

        return JSONResponse(
            content={"message": "Assignment retrieved successfully", "assignment": await _fetch_and_format_assignment(assignment)},
            status_code=200
        )
    except Exception as e:
        return JSONResponse(content={"message": f"Failed to get assignment: {str(e)}"}, status_code=500)