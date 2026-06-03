from fastapi import HTTPException, Depends
from bson import ObjectId
from core.database import (
    courses_collection, courses_videos_collection,
    courses_versions_collection, assignments_collection,
    notifications_collection, questions_collection
)
from helper_function.video_upload import delete_from_tencent_vod
from helper_function.apis_requests import get_current_user
import logging

logger = logging.getLogger(__name__)


async def delete_entire_course(
    course_id: str,
    token: str = Depends(get_current_user)
):
    """Delete entire course and all associated data from all collections"""
    try:
        if not ObjectId.is_valid(course_id):
            raise HTTPException(status_code=400, detail="Invalid course ID")

        course = await courses_collection.find_one({"_id": ObjectId(course_id)})
        if not course:
            raise HTTPException(status_code=404, detail="Course not found")

        deleted_files = []
        failed_deletions = []

        # Delete course image from Tencent VOD
        image = course.get("images") or {}
        if image.get("fileId"):
            if await delete_from_tencent_vod(image["fileId"]):
                deleted_files.append(f"Image: {image['fileId']}")
            else:
                failed_deletions.append(f"Image: {image['fileId']}")

        # Delete intro video from Tencent VOD
        intro_video = course.get("intro_videos") or {}
        if intro_video.get("fileId"):
            if await delete_from_tencent_vod(intro_video["fileId"]):
                deleted_files.append(f"Intro Video: {intro_video['fileId']}")
            else:
                failed_deletions.append(f"Intro Video: {intro_video['fileId']}")

        # Delete course videos from Tencent VOD + assignments + video documents
        video_ids = [v for v in (course.get("videos") or []) if isinstance(v, ObjectId)]

        if video_ids:
            async for video in courses_videos_collection.find({"_id": {"$in": video_ids}}):
                if video.get("fileId"):
                    if await delete_from_tencent_vod(video["fileId"]):
                        deleted_files.append(f"Video: {video['fileId']}")
                    else:
                        failed_deletions.append(f"Video: {video['fileId']}")

            # Collect assignment ids for question deletion
            assignment_ids = [
                a["_id"] async for a in assignments_collection.find(
                    {"lecture_id": {"$in": video_ids}}, {"_id": 1}
                )
            ]

            # Delete questions linked to those assignments
            if assignment_ids:
                await questions_collection.delete_many({"assignment_id": {"$in": assignment_ids}})

            # Delete assignments linked to these videos
            await assignments_collection.delete_many({"lecture_id": {"$in": video_ids}})

            # Delete video documents
            await courses_videos_collection.delete_many({"_id": {"$in": video_ids}})

        # Delete course versions
        await courses_versions_collection.delete_many({"course_id": ObjectId(course_id)})

        # Delete notifications linked to this course
        await notifications_collection.delete_many({"course_id": ObjectId(course_id)})

        # Delete the course document
        await courses_collection.delete_one({"_id": ObjectId(course_id)})

        response = {
            "success": True,
            "message": "Course deleted successfully",
            "data": {
                "course_id": course_id,
                "course_title": course.get("title", "Unknown"),
                "deleted_files": deleted_files,
                "failed_deletions": failed_deletions,
                "total_deleted": len(deleted_files),
                "total_failed": len(failed_deletions)
            }
        }

        if failed_deletions:
            response["message"] += f" (Warning: {len(failed_deletions)} files could not be deleted from Tencent Cloud)"

        return response

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting course {course_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to delete course: {str(e)}")
