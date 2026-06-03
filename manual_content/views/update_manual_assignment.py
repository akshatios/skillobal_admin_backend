from fastapi import Request, Depends, Path
from fastapi.responses import JSONResponse
from bson import ObjectId
from core.database import assignments_collection, courses_videos_collection, db
from helper_function.apis_requests import get_current_user

questions_collection = db["questions"]

DIFFICULTY_FIELD_MAP = {
    "easy": "easy_difficult_questions",
    "medium": "medium_difficult_questions",
    "hard": "hard_difficult_questions",
}

async def _resolve_assignment(lookup_id: str, by_video: bool = False):
    """Find assignment by assignment_id or video_id (lecture_id)"""
    if by_video:
        return await assignments_collection.find_one({"lecture_id": ObjectId(lookup_id)})
    return await assignments_collection.find_one({"_id": ObjectId(lookup_id)})

async def update_manual_assignment(
    request: Request,
    assignment_id: str = Path(...),
    token: str = Depends(get_current_user)
):
    try:
        import json

        if not ObjectId.is_valid(assignment_id):
            return JSONResponse(content={"message": "Invalid assignment ID format"}, status_code=400)

        body = await request.body()
        if "application/json" not in request.headers.get("content-type", ""):
            return JSONResponse(content={"message": "Use application/json content type"}, status_code=400)

        try:
            questions_to_update = json.loads(body.decode())
        except json.JSONDecodeError as e:
            return JSONResponse(content={"message": f"Invalid JSON format: {str(e)}"}, status_code=400)

        if not isinstance(questions_to_update, list):
            return JSONResponse(content={"message": "Request body must be an array of questions"}, status_code=400)

        assignment = await _resolve_assignment(assignment_id)
        if not assignment:
            return JSONResponse(content={"message": "Assignment not found"}, status_code=404)

        real_assignment_id = assignment["_id"]
        return await _process_update(questions_to_update, assignment, real_assignment_id)

    except Exception as e:
        return JSONResponse(content={"message": f"Failed to update assignment: {str(e)}"}, status_code=500)

async def update_assignment_by_video(
    request: Request,
    video_id: str = Path(...),
    token: str = Depends(get_current_user)
):
    try:
        import json

        if not ObjectId.is_valid(video_id):
            return JSONResponse(content={"message": "Invalid video ID format"}, status_code=400)

        body = await request.body()
        if "application/json" not in request.headers.get("content-type", ""):
            return JSONResponse(content={"message": "Use application/json content type"}, status_code=400)

        try:
            questions_to_update = json.loads(body.decode())
        except json.JSONDecodeError as e:
            return JSONResponse(content={"message": f"Invalid JSON format: {str(e)}"}, status_code=400)

        if not isinstance(questions_to_update, list):
            return JSONResponse(content={"message": "Request body must be an array of questions"}, status_code=400)

        assignment = await _resolve_assignment(video_id, by_video=True)
        if not assignment:
            return JSONResponse(content={"message": "No assignment found for this video"}, status_code=404)

        real_assignment_id = assignment["_id"]
        return await _process_update(questions_to_update, assignment, real_assignment_id)

    except Exception as e:
        return JSONResponse(content={"message": f"Failed to update assignment: {str(e)}"}, status_code=500)

async def _process_update(questions_to_update, assignment, real_assignment_id):
    assignment_id_str = str(real_assignment_id)
    updated_count = 0
    added_count = 0

    for update_q in questions_to_update:
        question_id = update_q.get("question_id")

        if question_id:
            if not ObjectId.is_valid(question_id):
                continue
            update_fields = {
                k: update_q[k]
                for k in ["question_type", "question", "options", "correct_answer", "answer_explanation"]
                if k in update_q
            }
            if not update_fields:
                continue
            result = await questions_collection.update_one(
                {"_id": ObjectId(question_id), "assignment_id": real_assignment_id},
                {"$set": update_fields}
            )
            if result.modified_count:
                updated_count += 1
        else:
            required = ["question_type", "question", "correct_answer", "difficulty_type"]
            if any(update_q.get(r) is None for r in required):
                continue
            difficulty = update_q["difficulty_type"]
            if difficulty not in DIFFICULTY_FIELD_MAP:
                continue
            new_doc = {
                "question_type": update_q["question_type"],
                "question": update_q["question"],
                "correct_answer": update_q["correct_answer"],
                "answer_explanation": update_q.get("answer_explanation"),
                "options": update_q.get("options", []),
                "difficulty_type": difficulty,
                "assignment_id": real_assignment_id,
                "course_id": assignment["course_id"],
                "lecture_id": assignment["lecture_id"],
            }
            insert_result = await questions_collection.insert_one(new_doc)
            array_field = f"cumulative_questions.{DIFFICULTY_FIELD_MAP[difficulty]}"
            await assignments_collection.update_one(
                {"_id": real_assignment_id},
                {"$push": {array_field: insert_result.inserted_id}}
            )
            added_count += 1

    if updated_count == 0 and added_count == 0:
        return JSONResponse(content={"message": "No questions updated or added. Check the provided data."}, status_code=400)

    return JSONResponse(
        content={
            "message": "Questions processed successfully",
            "assignment_id": assignment_id_str,
            "updated_questions_count": updated_count,
            "added_questions_count": added_count
        },
        status_code=200
    )
