"""
MongoDB helper functions for fetching course videos and saving results.
Updated to handle assignments collection and questions collection.
"""

import aiohttp
from pathlib import Path
from bson import ObjectId
from datetime import datetime
from typing import List, Dict, Any, Tuple, Optional

async def download_video_from_url(video_url: str, save_path: Path) -> None:
    """
    Download video from URL and save to local path.
    (UNCHANGED)
    """
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(video_url) as response:
                if response.status != 200:
                    raise Exception(f"Failed to download video. Status: {response.status}")
                
                # Download in chunks to handle large files
                chunk_size = 1024 * 1024  # 1MB chunks
                with open(save_path, 'wb') as f:
                    async for chunk in response.content.iter_chunked(chunk_size):
                        f.write(chunk)
                        
    except Exception as err:
        raise Exception(f"Video download failed: {err}")


# ============================================================================
# NEW: ASSIGNMENT COLLECTION HELPERS
# ============================================================================

async def create_assignment(
    course_id: str,
    lecture_id: str,
    summary_data: Dict[str, Any],
    assignments_collection
) -> str:
    """
    Create a new document in the assignments collection.
    Called when a courses_videos document has no assignment field yet.

    Returns:
        String ObjectId of the newly created assignment document.
    """
    try:
        assignment_doc = {
            "course_id": ObjectId(course_id),
            "lecture_id": ObjectId(lecture_id),
            "concise_summary": summary_data.get("concise_summary"),
            "detailed_summary": summary_data.get("detailed_summary"),
            "cumulative_summary_up_to_here": summary_data.get("cumulative_summary_up_to_here"),
            "processed_at": summary_data.get("processed_at", datetime.now()),
            "cumulative_questions": {
                "easy_difficult_questions": [],
                "medium_difficult_questions": [],
                "hard_difficult_questions": []
            }
        }
        result = await assignments_collection.insert_one(assignment_doc)
        return str(result.inserted_id)
    except Exception as err:
        raise Exception(f"Failed to create assignment: {err}")


async def update_assignment_summary(
    assignment_id: str,
    summary_data: Dict[str, Any],
    assignments_collection
) -> bool:
    """
    Update only the summary fields in an existing assignment document.
    Does NOT touch cumulative_questions.

    Returns:
        True if successful.
    """
    try:
        result = await assignments_collection.update_one(
            {"_id": ObjectId(assignment_id)},
            {
                "$set": {
                    "concise_summary": summary_data.get("concise_summary"),
                    "detailed_summary": summary_data.get("detailed_summary"),
                    "cumulative_summary_up_to_here": summary_data.get("cumulative_summary_up_to_here"),
                    "processed_at": summary_data.get("processed_at", datetime.now())
                }
            }
        )
        return result.modified_count > 0
    except Exception as err:
        raise Exception(f"Failed to update assignment summary: {err}")


async def set_assignment_id_on_video(
    video_id: str,
    assignment_id: str,
    courses_videos_collection
) -> bool:
    """
    Save the assignment ObjectId into courses_videos.assignment field.

    Returns:
        True if successful.
    """
    try:
        result = await courses_videos_collection.update_one(
            {"_id": ObjectId(video_id)},
            {"$set": {"assignment": ObjectId(assignment_id)}}
        )
        return result.modified_count > 0
    except Exception as err:
        raise Exception(f"Failed to set assignment_id on video: {err}")


# ============================================================================
# NEW: QUESTIONS COLLECTION HELPERS
# ============================================================================

async def save_questions_to_collection(
    question_dicts: List[Dict[str, Any]],
    assignment_id: str,
    course_id: str,
    lecture_id: str,
    difficulty: str,
    questions_collection
) -> List[ObjectId]:
    """
    Insert question documents into the questions collection.

    Args:
        question_dicts: List of question objects from LLM output for one difficulty level.
                        Each dict has: question_type, question, options, correct_answer, answer_explanation
        assignment_id: ObjectId string of the parent assignment
        course_id: ObjectId string of the course
        lecture_id: ObjectId string of the lecture (courses_videos._id)
        difficulty: "easy", "medium", or "hard"
        questions_collection: MongoDB questions collection

    Returns:
        List of inserted ObjectIds (in insertion order)
    """
    try:
        if not question_dicts:
            return []

        docs = []
        for q in question_dicts:
            doc = {
                "question_type": q.get("question_type"),
                "question": q.get("question"),
                "correct_answer": q.get("correct_answer"),
                "answer_explanation": q.get("answer_explanation"),
                "options": q.get("options", []),
                "difficulty_type": difficulty,
                "assignment_id": ObjectId(assignment_id),
                "course_id": ObjectId(course_id),
                "lecture_id": ObjectId(lecture_id)
            }
            docs.append(doc)

        result = await questions_collection.insert_many(docs)
        return result.inserted_ids
    except Exception as err:
        raise Exception(f"Failed to save questions to collection: {err}")


async def delete_questions_by_assignment(
    assignment_id: str,
    questions_collection
) -> int:
    """
    Delete ALL question documents linked to a given assignment_id.

    Returns:
        Count of deleted documents.
    """
    try:
        result = await questions_collection.delete_many(
            {"assignment_id": ObjectId(assignment_id)}
        )
        return result.deleted_count
    except Exception as err:
        raise Exception(f"Failed to delete questions for assignment {assignment_id}: {err}")


async def update_assignment_questions(
    assignment_id: str,
    easy_ids: List[ObjectId],
    medium_ids: List[ObjectId],
    hard_ids: List[ObjectId],
    assignments_collection
) -> bool:
    """
    Update cumulative_questions arrays in the assignment document with new question ObjectIds.

    Returns:
        True if successful.
    """
    try:
        result = await assignments_collection.update_one(
            {"_id": ObjectId(assignment_id)},
            {
                "$set": {
                    "cumulative_questions.easy_difficult_questions": easy_ids,
                    "cumulative_questions.medium_difficult_questions": medium_ids,
                    "cumulative_questions.hard_difficult_questions": hard_ids
                }
            }
        )
        return result.modified_count > 0
    except Exception as err:
        raise Exception(f"Failed to update assignment questions: {err}")


async def get_question_type_counts_from_assignment(
    assignment_id: str,
    assignments_collection,
    questions_collection
) -> Optional[Dict[str, Dict[str, int]]]:
    """
    Look up an assignment's cumulative_questions, fetch those question docs,
    and return counts grouped by difficulty then question_type.

    Returns:
        Dict like:
        {
            "easy":   {"mcq": 2, "subjective": 1, "trueFalse": 1, "fill": 0},
            "medium": {"mcq": 1, "subjective": 0, "trueFalse": 2, "fill": 1},
            "hard":   {"mcq": 1, "subjective": 1, "trueFalse": 0, "fill": 1}
        }
        Returns None if assignment not found or has no questions at all.
    """
    try:
        assignment_doc = await assignments_collection.find_one({"_id": ObjectId(assignment_id)})
        if not assignment_doc:
            return None

        cumulative_questions = assignment_doc.get("cumulative_questions", {})
        easy_ids = cumulative_questions.get("easy_difficult_questions", [])
        medium_ids = cumulative_questions.get("medium_difficult_questions", [])
        hard_ids = cumulative_questions.get("hard_difficult_questions", [])

        total_ids = len(easy_ids) + len(medium_ids) + len(hard_ids)
        if total_ids == 0:
            return None

        # Build result template
        empty_counts = {"mcq": 0, "subjective": 0, "trueFalse": 0, "fill": 0}
        result = {
            "easy": dict(empty_counts),
            "medium": dict(empty_counts),
            "hard": dict(empty_counts)
        }

        # Fetch and count per difficulty
        for difficulty, ids in [("easy", easy_ids), ("medium", medium_ids), ("hard", hard_ids)]:
            if not ids:
                continue
            cursor = questions_collection.find({"_id": {"$in": ids}})
            docs = await cursor.to_list(length=None)
            for doc in docs:
                q_type = doc.get("question_type")
                if q_type in result[difficulty]:
                    result[difficulty][q_type] += 1

        return result
    except Exception as err:
        raise Exception(f"Failed to get question type counts: {err}")


# ============================================================================
# LEGACY: kept for any callers that still use save_video_results
# ============================================================================

async def save_video_results(
    video_id: str,
    video_data: Dict[str, Any],
    courses_videos_collection
) -> bool:
    """
    LEGACY — saves ai_generated_content directly into courses_videos.
    Kept for backward compatibility. New code uses assignments collection instead.
    """
    try:
        # Prepare update document
        update_doc = {
            "$set": {
                "ai_generated_content": {
                    "individual_questions": video_data.get("individual_questions"),
                    "cumulative_questions": video_data.get("cumulative_questions"),
                    "concise_summary": video_data.get("concise_summary"),
                    "detailed_summary": video_data.get("detailed_summary"),
                    "cumulative_summary_up_to_here": video_data.get("cumulative_summary_up_to_here"),
                    "hinglish": video_data.get("hinglish", False),
                    "processed_at": video_data.get("processed_at")
                }
            }
        }
        
        # Update video document
        result = await courses_videos_collection.update_one(
            {"_id": ObjectId(video_id)},
            update_doc
        )
        
        return result.modified_count > 0
        
    except Exception as err:
        raise Exception(f"Failed to save video results: {err}")


def chunk_videos(videos: List[Dict], batch_size: int = 5) -> List[List[Dict]]:
    """
    Split videos list into batches of specified size for RAM management.
    (UNCHANGED)
    """
    batches = []
    for i in range(0, len(videos), batch_size):
        batches.append(videos[i:i + batch_size])
    return batches


async def cleanup_batch_files(batch_paths: List[Path]) -> None:
    """
    Clean up files from a processed batch to free RAM.
    (UNCHANGED)
    """
    import os
    import shutil
    
    for path in batch_paths:
        try:
            if path.exists():
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    os.remove(path)
        except Exception:
            pass  # Ignore cleanup errors

async def insert_assignment_id_after_video(
    video_id: str,
    assignment_id: str,
    courses_collection
) -> bool:
    """
    In the courses collection, find the course document whose 'videos' array
    contains ObjectId(video_id), then insert assignment_id as a string
    immediately after that ObjectId in the array.

    Example before: [ObjectId("v1"), ObjectId("v2"), ObjectId("v3")]
    After calling for v2: [ObjectId("v1"), ObjectId("v2"), "assignment_id_str", ObjectId("v3")]

    Returns:
        True if the course document was updated, False otherwise.
    """
    try:
        course_doc = await courses_collection.find_one(
            {"videos": ObjectId(video_id)}
        )
        if not course_doc:
            return False

        videos = course_doc.get("videos", [])

        # Find the index of the video_id ObjectId
        target_idx = None
        video_obj_id = ObjectId(video_id)
        for i, item in enumerate(videos):
            if isinstance(item, ObjectId) and item == video_obj_id:
                target_idx = i
                break

        if target_idx is None:
            return False

        # Insert the assignment_id string at the position right after the video
        result = await courses_collection.update_one(
            {"_id": course_doc["_id"]},
            {"$push": {"videos": {"$each": [assignment_id], "$position": target_idx + 1}}}
        )

        return result.modified_count > 0

    except Exception as err:
        raise Exception(f"Failed to insert assignment_id after video in courses: {err}")