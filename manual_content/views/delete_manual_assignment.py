from fastapi import Request, Depends, Path, Query, BackgroundTasks
from fastapi.responses import JSONResponse
from bson import ObjectId
from core.database import courses_videos_collection, courses_collection, assignments_collection, db
from helper_function.apis_requests import get_current_user
from ai_features.views.QuestionAnswerGenerationModel import GenerateSummariesAPI

questions_collection = db["questions"]


async def delete_manual_assignment(
    request: Request,
    background_tasks: BackgroundTasks,
    assignment_id: str = Query(..., description="Assignment ID to delete"),
    question_id: str = Query(None, description="Question ID to delete only that question"),
    token: str = Depends(get_current_user)
):
    try:
        if not ObjectId.is_valid(assignment_id):
            return JSONResponse(content={"message": "Invalid assignment ID format"}, status_code=400)

        assignment_oid = ObjectId(assignment_id)
        assignment = await assignments_collection.find_one({"_id": assignment_oid})
        if not assignment:
            return JSONResponse(content={"message": "Assignment not found"}, status_code=404)

        # If question_id provided, delete only that question
        if question_id:
            if not ObjectId.is_valid(question_id):
                return JSONResponse(content={"message": "Invalid question ID format"}, status_code=400)

            result = await questions_collection.delete_one(
                {"_id": ObjectId(question_id), "assignment_id": assignment_oid}
            )
            if result.deleted_count == 0:
                return JSONResponse(content={"message": "Question not found in this assignment"}, status_code=404)

            # Remove question id from cumulative_questions in assignment
            cumulative = assignment.get("cumulative_questions", {})
            for key in ["easy_difficult_questions", "medium_difficult_questions", "hard_difficult_questions"]:
                cumulative[key] = [i for i in cumulative.get(key, []) if str(i) != question_id]
            await assignments_collection.update_one(
                {"_id": assignment_oid},
                {"$set": {"cumulative_questions": cumulative}}
            )
            return JSONResponse(content={"message": "Question deleted successfully", "question_id": question_id}, status_code=200)

        # 1. Delete all questions for this assignment
        await questions_collection.delete_many({"assignment_id": assignment_oid})

        # 2. Remove assignment_id string from course videos array
        course_id = assignment.get("course_id")
        if course_id:
            course = await courses_collection.find_one({"_id": ObjectId(str(course_id))})
            if course and "videos" in course:
                updated_videos = [v for v in course["videos"] if str(v) != assignment_id]
                await courses_collection.update_one(
                    {"_id": ObjectId(str(course_id))},
                    {"$set": {"videos": updated_videos}}
                )

        # 3. Remove assignment field from courses_videos document
        lecture_id = assignment.get("lecture_id")
        if lecture_id:
            await courses_videos_collection.update_one(
                {"_id": lecture_id},
                {"$unset": {"assignment": "", "is_manual": ""}}
            )

        # 4. Delete the assignment document itself
        await assignments_collection.delete_one({"_id": assignment_oid})

        # 5. Trigger GenerateSummariesAPI in background with same course_id
        if course_id:
            background_tasks.add_task(GenerateSummariesAPI, request, token, str(course_id))

        return JSONResponse(content={"message": "Assignment deleted successfully", "assignment_id": assignment_id}, status_code=200)

    except Exception as e:
        return JSONResponse(content={"message": f"Failed to delete: {str(e)}"}, status_code=500)
