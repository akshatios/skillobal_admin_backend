from datetime import datetime
from fastapi import Request, Depends, Path, Form
from fastapi.responses import JSONResponse
from bson import ObjectId
from core.database import courses_videos_collection, courses_collection, assignments_collection, db
from helper_function.apis_requests import get_current_user
from typing import List, Dict, Any, Optional

questions_collection = db["questions"]

async def create_assignment(
    request: Request,
    video_id: str = Path(...),
    token: str = Depends(get_current_user)
):
    """
    create  assignment questions - handles both JSON body and form data
    """
    try:
        import json
        
        # Validate video_id
        if not ObjectId.is_valid(video_id):
            return JSONResponse(
                content={"message": "Invalid video ID format"},
                status_code=400
            )
        
        # Get request body
        body = await request.body()
        content_type = request.headers.get("content-type", "")
        
        # Parse questions from request
        if "application/json" in content_type:
            # JSON body request
            try:
                parsed_questions = json.loads(body.decode())
            except json.JSONDecodeError as e:
                return JSONResponse(
                    content={"message": f"Invalid JSON format: {str(e)}"},
                    status_code=400
                )
        elif "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
            # Form data request - get from form
            form_data = await request.form()
            questions_data = form_data.get("questions_data")
            if not questions_data:
                return JSONResponse(
                    content={"message": "questions_data field required in form data"},
                    status_code=400
                )
            try:
                parsed_questions = json.loads(questions_data)
            except json.JSONDecodeError as e:
                return JSONResponse(
                    content={"message": f"Invalid JSON format in questions_data: {str(e)}"},
                    status_code=400
                )
        else:
            return JSONResponse(
                content={"message": "Unsupported content type. Use application/json or form-data"},
                status_code=400
            )
        
        # Check if video exists
        video = await courses_videos_collection.find_one({"_id": ObjectId(video_id)})
        if not video:
            return JSONResponse(
                content={"message": "Video not found"},
                status_code=404
            )
        
        course_oid = ObjectId(video.get("course_id"))
        lecture_oid = ObjectId(video_id)

        # Check if assignment already exists - first via video.assignment field, then by lecture_id in assignments collection
        existing_assignment_id = video.get("assignment")
        existing_assignment = None
        if existing_assignment_id:
            existing_assignment = await assignments_collection.find_one({"_id": existing_assignment_id})
        if not existing_assignment:
            existing_assignment = await assignments_collection.find_one({"lecture_id": lecture_oid})

        organized_questions = {
            "easy_difficult_questions": [],
            "medium_difficult_questions": [],
            "hard_difficult_questions": []
        }
        new_cumulative_ids = {
            "easy_difficult_questions": [],
            "medium_difficult_questions": [],
            "hard_difficult_questions": []
        }

        total_questions = 0

        for q in parsed_questions:
            difficulty = q.get("difficulty", "medium").lower()

            question_type_mapping = {
                "Multiple Choice": "mcq",
                "Fill in the Blank": "fill",
                "True/False": "trueFalse",
                "Subjective": "subjective"
            }
            mapped_type = question_type_mapping.get(q.get("question_type", "mcq"), q.get("question_type", "mcq"))

            formatted_q = {
                "question_type": mapped_type,
                "question": q.get("question", ""),
                "options": q.get("options"),
                "correct_answer": q.get("correct_answer", ""),
                "answer_explanation": q.get("answer_explanation", "")
            }

            if difficulty == "easy":
                organized_questions["easy_difficult_questions"].append(formatted_q)
            elif difficulty == "hard":
                organized_questions["hard_difficult_questions"].append(formatted_q)
            else:
                organized_questions["medium_difficult_questions"].append(formatted_q)

            total_questions += 1

        if existing_assignment:
            # Use existing assignment_id, add questions to it
            assignment_id = existing_assignment["_id"]
            assignment_id_str = str(assignment_id)

            # Get existing cumulative_ids and merge
            existing_cumulative = existing_assignment.get("cumulative_questions", {
                "easy_difficult_questions": [],
                "medium_difficult_questions": [],
                "hard_difficult_questions": []
            })

            for difficulty_key, qs in organized_questions.items():
                for q in qs:
                    q_doc = {
                        **q,
                        "assignment_id": assignment_id,
                        "course_id": course_oid,
                        "lecture_id": lecture_oid
                    }
                    q_result = await questions_collection.insert_one(q_doc)
                    new_cumulative_ids[difficulty_key].append(q_result.inserted_id)
                    existing_cumulative[difficulty_key].append(q_result.inserted_id)

            await assignments_collection.update_one(
                {"_id": assignment_id},
                {"$set": {"cumulative_questions": existing_cumulative, "is_manual": True}}
            )

            # Ensure video document is linked to this assignment
            await courses_videos_collection.update_one(
                {"_id": ObjectId(video_id)},
                {"$set": {"assignment": assignment_id, "is_manual": True}}
            )

            # Ensure assignment_id_str is in course videos array after this video (if not already)
            course_id = video.get("course_id")
            course = await courses_collection.find_one({"_id": ObjectId(course_id)})
            if course and "videos" in course:
                videos_array = course["videos"]
                already_in_array = any(isinstance(v, str) and v == assignment_id_str for v in videos_array)
                if not already_in_array:
                    for i, video_ref in enumerate(videos_array):
                        if isinstance(video_ref, ObjectId) and str(video_ref) == video_id:
                            videos_array.insert(i + 1, assignment_id_str)
                            await courses_collection.update_one(
                                {"_id": ObjectId(course_id)},
                                {"$set": {"videos": videos_array}}
                            )
                            break
        else:
            # No existing assignment - create new one
            cumulative_ids = {
                "easy_difficult_questions": [],
                "medium_difficult_questions": [],
                "hard_difficult_questions": []
            }
            assignment_doc = {
                "lecture_id": lecture_oid,
                "course_id": course_oid,
                "is_manual": True,
                "cumulative_questions": cumulative_ids
            }
            assignment_result = await assignments_collection.insert_one(assignment_doc)
            assignment_id = assignment_result.inserted_id
            assignment_id_str = str(assignment_id)

            for difficulty_key, qs in organized_questions.items():
                for q in qs:
                    q_doc = {
                        **q,
                        "assignment_id": assignment_id,
                        "course_id": course_oid,
                        "lecture_id": lecture_oid
                    }
                    q_result = await questions_collection.insert_one(q_doc)
                    cumulative_ids[difficulty_key].append(q_result.inserted_id)
                    new_cumulative_ids[difficulty_key].append(q_result.inserted_id)

            await assignments_collection.update_one(
                {"_id": assignment_id},
                {"$set": {"cumulative_questions": cumulative_ids}}
            )

            # Add assignment id to the video document
            await courses_videos_collection.update_one(
                {"_id": ObjectId(video_id)},
                {"$set": {"assignment": assignment_id, "is_manual": True}}
            )

            # Add assignment_id_str to course videos array after this video
            course_id = video.get("course_id")
            course = await courses_collection.find_one({"_id": ObjectId(course_id)})
            if course and "videos" in course:
                videos_array = course["videos"]
                for i, video_ref in enumerate(videos_array):
                    if isinstance(video_ref, ObjectId) and str(video_ref) == video_id:
                        videos_array.insert(i + 1, assignment_id_str)
                        await courses_collection.update_one(
                            {"_id": ObjectId(course_id)},
                            {"$set": {"videos": videos_array}}
                        )
                        break
        
        return JSONResponse(
            content={
                "success": True,
                "message": "Assignment questions saved successfully"
            },
            status_code=200
        )
        
    except Exception as e:
        return JSONResponse(
            content={"message": f"Failed to save assignment: {str(e)}"},
            status_code=500
        )