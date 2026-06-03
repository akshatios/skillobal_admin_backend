from fastapi import HTTPException, Depends
from bson import ObjectId
from core.database import courses_collection, courses_videos_collection, db, users_collection, assignments_collection
from helper_function.apis_requests import get_current_user


layout_collection = db['layout']

def convert_objectids(obj):
    """Recursively convert ObjectIds to strings"""
    if isinstance(obj, ObjectId):
        return str(obj)
    elif isinstance(obj, dict):
        return {key: convert_objectids(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [convert_objectids(item) for item in obj]
    else:
        return obj

async def validate_course_references(course: dict) -> dict:
    """Remove invalid ObjectId references from course fields."""
    for field in ("category_id", "language_id", "instructor_id", "layout_id"):
        if field in course and isinstance(course[field], list):
            course[field] = [v for v in course[field] if isinstance(v, ObjectId)]
    return course

async def get_course_details(
    course_id: str,
    token: str = Depends(get_current_user)
):
    """Get complete details of a specific course including all videos"""
    try:
        # Validate course_id
        if not ObjectId.is_valid(course_id):
            raise HTTPException(status_code=400, detail={"success": False, "message": "Invalid course ID"})
        
        # Get course details
        course = await courses_collection.find_one({"_id": ObjectId(course_id)})
        if not course:
            raise HTTPException(status_code=404, detail={"success": False, "message": "Course not found"})
        
        # If course has status_message key, it was created by Instructor
        if "status_message" in course:
            raise HTTPException(status_code=403, detail={"success": False, "message": "We couldn’t find any course data created by the Instructor for updating."})
        
        # Validate and clean invalid references
        course = await validate_course_references(course)
        
        # Handle layout_id - filter out layouts with status=false
        if "layout_id" in course and course["layout_id"]:
            valid_layout_ids = []
            for layout_id in course["layout_id"]:
                layout = await layout_collection.find_one({"_id": layout_id, "status": True})
                if layout:
                    valid_layout_ids.append(layout_id)
            course["layout_id"] = valid_layout_ids
        else:
            course["layout_id"] = []
        
        # Fetch complete video details - handle mixed array
        assignment_in_videos = False
        if "videos" in course and course["videos"]:
            # Collect video ObjectIds and assignment ObjectId strings
            video_object_ids = [v for v in course["videos"] if isinstance(v, ObjectId)]
            assignment_strings = [str(v) for v in course["videos"] if isinstance(v, str) and ObjectId.is_valid(v)]
            assignment_in_videos = bool(assignment_strings)
            try:
                # Get video documents
                videos_cursor = courses_videos_collection.find({"_id": {"$in": video_object_ids}}).sort("order", 1)
                video_docs = {str(v["_id"]): v async for v in videos_cursor}
                # Get assignment documents
                assignment_oids = [ObjectId(aid) for aid in assignment_strings]
                assignment_docs = {}
                async for asgn in assignments_collection.find({"_id": {"$in": assignment_oids}}):
                    assignment_docs[str(asgn["_id"])] = asgn
                # Build videos_details in sequence and collect course-level data
                videos_details = []
                first_video_questions = 0
                course_hinglish = False
                course_is_manual = False
                for item in course["videos"]:
                    if isinstance(item, ObjectId):
                        video = video_docs.get(str(item))
                        if video:
                            ai_content = video.get("ai_generated_content", {})
                            individual_questions = ai_content.get("individual_questions", {})
                            question_count = 0
                            for category in ["easy_difficult_questions", "medium_difficult_questions", "hard_difficult_questions"]:
                                if category in individual_questions:
                                    question_count += len(individual_questions[category])
                            if first_video_questions == 0 and question_count > 0:
                                first_video_questions = question_count
                            if ai_content.get("hinglish", False):
                                course_hinglish = True
                            if video.get("is_manual", False):
                                course_is_manual = True
                            video["id"] = str(video["_id"])
                            video.pop("_id", None)
                            video.pop("type", None)
                            video.pop("created_at", None)
                            video.pop("course_id", None)
                            if assignment_in_videos:
                                video["is_manual"] = video.get("is_manual", False)
                            else:
                                video.pop("is_manual", None)
                            video.pop("ai_generated_content", None)
                            videos_details.append(video)
                    elif isinstance(item, str) and ObjectId.is_valid(item):
                        assignment = assignment_docs.get(item)
                        if assignment:
                            videos_details.append({
                                "id": str(assignment["_id"]),
                                "lecture_id": str(assignment["lecture_id"]) if "lecture_id" in assignment else "",
                                "is_manual": assignment.get("is_manual", False),
                                "type": "assignment"
                            })
                course["videos_details"] = videos_details
                course["number_of_question"] = first_video_questions
                course["hinglish"] = course_hinglish
                course["is_manual"] = course_is_manual
            except Exception as e:
                course["videos_details"] = []
                course["number_of_question"] = 0
                course["hinglish"] = False
        else:
            course["videos_details"] = []
            course["number_of_question"] = 0
            course["hinglish"] = False
            course["is_manual"] = False
 
        # Remove videos array (keep only videos_details)
        if "videos" in course:
            del course["videos"]
        
        # Clean intro_videos and images - remove type and uploaded_at
        if "intro_videos" in course and course["intro_videos"]:
            course["intro_videos"].pop("type", None)
            course["intro_videos"].pop("uploaded_at", None)
        
        if "images" in course and course["images"]:
            course["images"].pop("type", None)
            course["images"].pop("uploaded_at", None)
        
        # Ensure skills field is included
        if "skills" not in course:
            course["skills"] = []
        
        # Get instructor details
        instructor_with_names = []
        if "instructor_id" in course and course["instructor_id"]:
            for inst_id in course["instructor_id"]:
                instructor = await users_collection.find_one({"_id": inst_id, "role": "Instructor"})
                if instructor:
                    instructor_with_names.append({
                        "id": str(instructor["_id"]),
                        "name": instructor.get("name", "")
                    })
        
        # Build response in required format
        response_data = {
            "id": str(course["_id"]),
            "title": course.get("title", ""),
            "description": course.get("description", ""),
            "category_id": [str(id) for id in course.get("category_id", [])],
            "language_id": [str(id) for id in course.get("language_id", [])],
            "visible": course.get("visible", False),
            "skills": course.get("skills", []),
            "course_image_url": course.get("images", {}).get("course_image_url", "") if course.get("images") else "",
            "videoUrl": course.get("intro_videos", {}).get("videoUrl", "") if course.get("intro_videos") else "",
            "rating": course.get("rating", 0),
            "price": course.get("price", 0),
            "instructor_id": instructor_with_names,
            "layout_id": [str(id) for id in course.get("layout_id", [])],
            "videos_details": convert_objectids(course.get("videos_details", [])),
            "number_of_question": course.get("number_of_question", 0),
            "hinglish": course.get("hinglish", False)
        }
        # Only add is_manual at top level if assignment string is present in course['videos']
        if assignment_in_videos:
            is_manual_top = False
            for v in course.get("videos_details", []):
                if isinstance(v, dict) and v.get("is_manual", False):
                    is_manual_top = True
                    break
            response_data["is_manual"] = is_manual_top
        
        # Only add optional fields if they exist in database
        if "status" in course:
            response_data["status"] = course["status"]
        if "status_message" in course:
            response_data["status_message"] = course["status_message"]
        if "created_at" in course:
            response_data["created_at"] = course["created_at"]
        
        return {
            "success": True,
            "message": "Course details fetched successfully",
            "data": response_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail={"success": False, "message": "Something went wrong while fetching course details"})