from typing import Dict, Any, List, Optional
from fastapi import Depends, HTTPException
from bson import ObjectId
import logging

from core.database import (
    courses_collection,
    courses_videos_collection,
    courses_versions_collection,
    users_collection,
    assignments_collection,
    categories_collection,
    languages_collection,
    db,
)
from helper_function.apis_requests import get_current_user
layout_collection = db["layout"]
logger = logging.getLogger(__name__)


# ==========================================================
# 🔹 Content Versions Helpers
# ==========================================================

def serialize(value):
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, dict):
        return {k: serialize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [serialize(i) for i in value]
    return value

async def map_special_fields(field: str, value):
    """Serialize special field values."""
    return serialize(value)

# Maps payload field names to response_data field names
FIELD_ALIAS_MAP = {
    "layout_id": "layout",
    "category_id": "category",
    "language_id": "language",
    "instructor_id": "instructor",
}

def typed_current_key(value) -> str:
    if isinstance(value, dict):
        return "current_dict_value"
    if isinstance(value, list):
        return "current_array_value"
    if isinstance(value, bool):
        return "current_bool_value"
    if isinstance(value, (int, float)):
        return "current_int_value"
    return "current_value"


async def build_current_values(course, version):
    result = []
    for act in version.get("actions", []):
        t = act["type"]
        payload = act["payload"]

        if t == "course_update":
            for field in payload.keys():
                response_field = FIELD_ALIAS_MAP.get(field, field)
                value = await map_special_fields(field, course.get(response_field))
                if value is None:
                    continue
                key = typed_current_key(value)
                result.append({"type": "course", "field": FIELD_ALIAS_MAP.get(field, field), key: value})

        elif t == "lecture_update":
            lecture_id_raw = payload["lecture_id"]
            lecture_id = ObjectId(str(lecture_id_raw)) if not isinstance(lecture_id_raw, ObjectId) else lecture_id_raw
            video = await courses_videos_collection.find_one({"_id": lecture_id})
            if not video:
                continue
            changed = {k: serialize(video.get(k)) for k in payload.keys() if k != "lecture_id" and video.get(k) is not None}
            if video.get("is_manual") is not None:
                changed["is_manual"] = video["is_manual"]
            if changed:
                result.append({"type": "lecture_update", "lecture_id": str(lecture_id), "current_dict_value": changed})

        elif t == "assignment_question_update":
            question_id = payload.get("question_id")
            if not question_id:
                continue
            assignment_id = payload.get("assignment_id")
            is_manual = None
            if assignment_id and ObjectId.is_valid(str(assignment_id)):
                asgn = await assignments_collection.find_one({"_id": ObjectId(str(assignment_id))}, {"is_manual": 1})
                if asgn:
                    is_manual = asgn.get("is_manual")
            entry = {"type": "assignment_question_update", "question_id": str(question_id)}
            if is_manual is not None:
                entry["is_manual"] = is_manual
            result.append(entry)

    return result


def typed_new_key(value) -> str:
    if isinstance(value, dict):
        return "new_dict_value"
    if isinstance(value, list):
        return "new_array_value"
    if isinstance(value, bool):
        return "new_bool_value"
    if isinstance(value, (int, float)):
        return "new_int_value"
    return "new_value"


async def resolve_course_field(field: str, value):
    """Resolve _id fields to human-readable names (list of strings)."""
    if field == "category_id":
        cats = await get_categories([ObjectId(str(v)) if not isinstance(v, ObjectId) else v for v in value])
        return [c["name"] for c in cats]
    if field == "language_id":
        langs = await get_languages([ObjectId(str(v)) if not isinstance(v, ObjectId) else v for v in value])
        return [l["name"] for l in langs]
    if field == "layout_id":
        return await get_layouts([ObjectId(str(v)) if not isinstance(v, ObjectId) else v for v in value])
    if field == "instructor_id":
        insts = await get_instructors([ObjectId(str(v)) if not isinstance(v, ObjectId) else v for v in value])
        return [i["name"] for i in insts]
    return serialize(value)


async def extract_pending_changes(version):
    pending = []
    for act in version.get("actions", []):
        t = act["type"]
        payload = act["payload"]

        if t == "course_update":
            for field, raw_value in payload.items():
                value = await resolve_course_field(field, raw_value) if isinstance(raw_value, list) and field.endswith("_id") else serialize(raw_value)
                key = typed_new_key(value)
                pending.append({"type": "course", "field": FIELD_ALIAS_MAP.get(field, field), key: value})

        elif t == "lecture_update":
            lecture_id = serialize(payload.get("lecture_id"))
            changed = {k: serialize(v) for k, v in payload.items() if k != "lecture_id"}
            if changed:
                pending.append({"type": "lecture_update", "lecture_id": str(lecture_id), "new_dict_value": changed})

        elif t in ["assignment_question_update", "assignment_question_add", "assignment.question_update", "assignment.question_add"]:
            assignment_id = payload.get("assignment_id")
            is_manual = None
            if assignment_id and ObjectId.is_valid(str(assignment_id)):
                asgn = await assignments_collection.find_one({"_id": ObjectId(str(assignment_id))}, {"is_manual": 1})
                if asgn:
                    is_manual = asgn.get("is_manual")
            lecture_id = payload.get("lecture_id")
            if lecture_id and ObjectId.is_valid(str(lecture_id)):
                video = await courses_videos_collection.find_one({"_id": ObjectId(str(lecture_id))}, {"is_manual": 1})
                if video and is_manual is None:
                    is_manual = video.get("is_manual")
            entry = {"type": t, **{k: serialize(v) for k, v in payload.items()}}
            if is_manual is not None:
                entry["is_manual"] = is_manual
            pending.append(entry)

        elif t == "assignment.add":
            assignment = payload.get("assignment", {})
            lecture_id = assignment.get("lecture_id")
            is_manual = None
            if lecture_id and ObjectId.is_valid(str(lecture_id)):
                video = await courses_videos_collection.find_one({"_id": ObjectId(str(lecture_id))}, {"is_manual": 1})
                if video:
                    is_manual = video.get("is_manual")
            entry = {"type": t, **{k: serialize(v) for k, v in payload.items()}}
            if is_manual is not None:
                entry["is_manual"] = is_manual
            pending.append(entry)

        else:
            pending.append({"type": t, **{k: serialize(v) for k, v in payload.items()}})

    return pending


# ==========================================================
# 🔹 Utility Functions
# ==========================================================

def validate_object_id(course_id: str) -> ObjectId:
    """Validate and convert course_id to ObjectId."""
    if not ObjectId.is_valid(course_id):
        raise HTTPException(status_code=400, detail="Invalid course ID")
    return ObjectId(course_id)


async def get_course_or_404(course_oid: ObjectId) -> Dict[str, Any]:
    """Fetch course or raise 404."""
    course = await courses_collection.find_one({"_id": course_oid})
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    return course


async def filter_valid_layouts(layout_ids: List[ObjectId]) -> List[ObjectId]:
    """Return only layouts with status=True."""
    valid_layouts = []
    for layout_id in layout_ids:
        layout = await layout_collection.find_one(
            {"_id": layout_id, "status": True}
        )
        if layout:
            valid_layouts.append(layout_id)
    return valid_layouts


async def fetch_video_documents(video_ids: List[ObjectId]) -> Dict[str, Dict]:
    """Fetch video documents sorted by order."""
    video_docs = {}

    if not video_ids:
        return video_docs

    cursor = (
        courses_videos_collection
        .find({"_id": {"$in": video_ids}})
        .sort("order", 1)
    )

    async for video in cursor:
        video_docs[str(video["_id"])] = video

    return video_docs


async def fetch_assignment_documents(assignment_ids: List[str]) -> Dict[str, Dict]:
    """Fetch assignment documents."""
    assignment_docs = {}

    if not assignment_ids:
        return assignment_docs

    assignment_oids = [ObjectId(aid) for aid in assignment_ids if ObjectId.is_valid(aid)]
    
    cursor = assignments_collection.find({"_id": {"$in": assignment_oids}})

    async for assignment in cursor:
        assignment_docs[str(assignment["_id"])] = assignment

    return assignment_docs


def extract_question_metadata(video: Dict[str, Any]) -> Dict[str, Any]:
    """Extract question count, hinglish and manual flags."""
    question_count = 0
    hinglish = False

    ai_content = video.get("ai_generated_content") or {}
    individual_questions = ai_content.get("individual_questions") or {}

    for level in [
        "easy_difficult_questions",
        "medium_difficult_questions",
        "hard_difficult_questions",
    ]:
        question_count += len(individual_questions.get(level, []))

    hinglish = ai_content.get("hinglish", False)
    is_manual = video.get("is_manual", False)

    return {
        "question_count": question_count,
        "hinglish": hinglish,
        "is_manual": is_manual,
    }


def clean_video_document(video: Dict[str, Any], keep_manual: bool) -> Dict[str, Any]:
    """Remove unwanted fields from video."""
    video["id"] = str(video["_id"])
    video.pop("_id", None)
    video.pop("type", None)
    video.pop("created_at", None)
    video.pop("course_id", None)
    video.pop("ai_generated_content", None)

    if not keep_manual:
        video.pop("is_manual", None)

    # Convert any remaining ObjectId fields to string
    for key, value in video.items():
        if isinstance(value, ObjectId):
            video[key] = str(value)

    return video


async def get_instructors(instructor_ids: List[ObjectId]) -> List[Dict[str, str]]:
    """Fetch instructor names."""
    instructors = []
    for inst_id in instructor_ids:
        oid = ObjectId(str(inst_id)) if not isinstance(inst_id, ObjectId) else inst_id
        user = await users_collection.find_one({"_id": oid, "role": {"$regex": "^instructor$", "$options": "i"}})
        if user:
            instructors.append({"id": str(user["_id"]), "name": user.get("name", "")})
    return instructors


async def get_categories(category_ids: List) -> List[Dict[str, str]]:
    """Fetch category id and name."""
    result = []
    for cat_id in category_ids:
        oid = ObjectId(str(cat_id)) if not isinstance(cat_id, ObjectId) else cat_id
        cat = await categories_collection.find_one({"_id": oid})
        if cat:
            result.append({"id": str(cat["_id"]), "name": cat.get("name", "")})
    return result


async def get_languages(language_ids: List) -> List[Dict[str, str]]:
    """Fetch language id and name."""
    result = []
    for lang_id in language_ids:
        oid = ObjectId(str(lang_id)) if not isinstance(lang_id, ObjectId) else lang_id
        lang = await languages_collection.find_one({"_id": oid})
        if lang:
            result.append({"id": str(lang["_id"]), "name": lang.get("name", "")})
    return result


async def get_layouts(layout_ids: List) -> List[Dict[str, str]]:
    """Fetch layout id and title."""
    result = []
    for lay_id in layout_ids:
        oid = ObjectId(str(lay_id)) if not isinstance(lay_id, ObjectId) else lay_id
        lay = await layout_collection.find_one({"_id": oid})
        if lay:
            result.append({"id": str(lay["_id"]), "title": lay.get("title", "")})
    return result


# ==========================================================
# 🔹 Main Controller
# ==========================================================

async def get_specific_course_details(
    course_id: str,
    token: str = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Retrieve complete course details including videos,
    instructors, layout, and computed metadata.
    """

    try:
        # --------------------------------------------------
        # 1️⃣ Validate & Fetch Course
        # --------------------------------------------------
        course_oid = validate_object_id(course_id)
        course = await get_course_or_404(course_oid)

        # --------------------------------------------------
        # 2️⃣ Validate Layout References
        # --------------------------------------------------
        layout_ids = course.get("layout_id", [])
        course["layout_id"] = await filter_valid_layouts(layout_ids)
    
        # --------------------------------------------------
        # 3️⃣ Process Videos
        # --------------------------------------------------
        videos_details = []
        number_of_question = 0
        course_hinglish = False
        course_is_manual = False
        assignment_in_videos = False

        raw_videos = course.get("videos", [])

        # Separate video ObjectIds and assignment ObjectId strings
        video_object_ids = []
        assignment_strings = []

        for v in raw_videos:
            if isinstance(v, ObjectId):
                video_object_ids.append(v)
            elif isinstance(v, str) and ObjectId.is_valid(v):
                assignment_strings.append(v)

        video_docs = await fetch_video_documents(video_object_ids)
        assignment_docs = await fetch_assignment_documents(assignment_strings)

        # Check if any assignment exists in this course
        if assignment_strings:
            assignment_in_videos = True

        for item in raw_videos:
            # Assignment ObjectId string
            if isinstance(item, str) and ObjectId.is_valid(item):
                assignment = assignment_docs.get(item)
                if assignment:
                    ai_content = assignment.get("ai_generated_content") or {}
                    cumulative_questions = ai_content.get("cumulative_questions") or {}
                    for difficulty in ["easy_difficult_questions", "medium_difficult_questions", "hard_difficult_questions"]:
                        for q in cumulative_questions.get(difficulty, []):
                            if "_id" in q:
                                q["_id"] = str(q["_id"])

                    assignment_data = {
                        "id": str(assignment["_id"]),
                        "lecture_id": str(assignment["lecture_id"]),
                        "is_manual": assignment.get("is_manual", False),
                        "type": "assignment"
                    }
                    videos_details.append(assignment_data)
                continue

            # Video ObjectId
            item_str = str(item)
            video = video_docs.get(item_str)

            if not video:
                continue

            metadata = extract_question_metadata(video)

            if number_of_question == 0:
                number_of_question = metadata["question_count"]

            if metadata["hinglish"]:
                course_hinglish = True

            if metadata["is_manual"]:
                course_is_manual = True

            cleaned_video = clean_video_document(
                video,
                keep_manual=True
            )

            videos_details.append(cleaned_video)

        # --------------------------------------------------
        # 4️⃣ Remove Raw Video Array
        # --------------------------------------------------
        course.pop("videos", None)

        # --------------------------------------------------
        # 5️⃣ Clean Intro Media
        # --------------------------------------------------
        if course.get("intro_videos"):
            course["intro_videos"].pop("type", None)
            course["intro_videos"].pop("uploaded_at", None)

        if course.get("images"):
            course["images"].pop("type", None)
            course["images"].pop("uploaded_at", None)

        # --------------------------------------------------
        # 6️⃣ Instructor Details
        # --------------------------------------------------
        instructor_data = await get_instructors(
            course.get("instructor_id", [])
        )

        # --------------------------------------------------
        # 7️⃣ Build Final Response
        # --------------------------------------------------
        response_data = {
            "id": str(course["_id"]),
            "title": course.get("title", ""),
            "description": course.get("description", ""),
            "category": await get_categories(course.get("category_id", [])),
            "language": await get_languages(course.get("language_id", [])),
            "visible": course.get("visible", False),
            "skills": course.get("skills", []),
            "course_image_url": course.get("images", {}).get("course_image_url", ""),
            "videoUrl": course.get("intro_videos", {}).get("videoUrl", ""),
            "rating": course.get("rating", 0),
            "price": course.get("price", 0),
            "instructor": instructor_data,
            "layout": await get_layouts(course.get("layout_id", [])),
            "videos_details": videos_details,
            "number_of_question": number_of_question,
            "hinglish": course_hinglish,
        }

        if assignment_in_videos:
            response_data["is_manual"] = course_is_manual

        if "created_at" in course:
            response_data["created_at"] = course["created_at"]

        # --------------------------------------------------
        # 8️⃣ Content Versions
        # --------------------------------------------------
        version = await courses_versions_collection.find_one(
            {
                "$or": [
                    {"course_id": course_oid},
                    {"course_id": course_id}
                ],
                "status": {"$nin": ["successful", "Successful"]},
                "visible": True
            },
            sort=[("_id", -1)]
        )

        # status & status_message: courses_versions se lo agar available ho, warna courses se
        for field in ["status", "status_message"]:
            if version and field in version:
                response_data[field] = version[field]
            elif field in course:
                response_data[field] = course[field]

        if version:
            response_data["content_versions"] = {
                "current_live": await build_current_values(response_data, version),
                "pending_updates": await extract_pending_changes(version)
            }

        return {
            "success": True,
            "message": "Course details fetched successfully",
            "data": response_data,
        }

    except HTTPException:
        raise

    except Exception as e:
        logger.error(
            f"Error fetching course details {course_id}: {str(e)}",
            exc_info=True
        )
        raise HTTPException(
            status_code=500,
            detail="Something went wrong while fetching course details",
        )
