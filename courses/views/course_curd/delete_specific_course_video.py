from fastapi import HTTPException, Depends, BackgroundTasks, Request
from bson import ObjectId
from core.database import courses_collection, courses_videos_collection, assignments_collection, questions_collection
from helper_function.video_upload import delete_from_tencent_vod
from helper_function.apis_requests import get_current_user
from ai_features.views.QuestionAnswerGenerationModel import GenerateSummariesAPI
import logging

logger = logging.getLogger(__name__)

async def delete_course_video_by_fileid(
    request: Request,
    background_tasks: BackgroundTasks,
    course_id: str,
    file_id: str,
    token: str = Depends(get_current_user)
):
    """Delete specific course video by fileId"""
    try:
        if not ObjectId.is_valid(course_id):
            raise HTTPException(status_code=400, detail="Invalid course ID")

        existing_course = await courses_collection.find_one({"_id": ObjectId(course_id)})
        if not existing_course:
            raise HTTPException(status_code=404, detail="Course not found")

        video_ids = existing_course.get("videos") or []
        if not video_ids:
            raise HTTPException(status_code=404, detail="Course has no videos")

        # Find video document by fileId (only among ObjectId entries)
        object_id_videos = [v for v in video_ids if isinstance(v, ObjectId)]
        video_to_delete = await courses_videos_collection.find_one({
            "_id": {"$in": object_id_videos},
            "fileId": file_id
        })

        if not video_to_delete:
            raise HTTPException(status_code=404, detail=f"Video with fileId {file_id} not found")

        deleted_video_id = video_to_delete["_id"]
        deleted_video_id_str = str(deleted_video_id)

        # Find assignment linked to this video (if any)
        assignment = await assignments_collection.find_one({"lecture_id": deleted_video_id})

        # Build updated videos array:
        # Remove the video ObjectId and its linked assignment string (if present)
        assignment_id_str = str(assignment["_id"]) if assignment else None
        updated_videos = [
            v for v in video_ids
            if v != deleted_video_id and v != assignment_id_str
        ]

        # Update course videos array
        await courses_collection.update_one(
            {"_id": ObjectId(course_id)},
            {"$set": {"videos": updated_videos}}
        )

        # Delete all questions and assignment document
        if assignment:
            await questions_collection.delete_many({"assignment_id": assignment["_id"]})
            await assignments_collection.delete_one({"_id": assignment["_id"]})

        # Delete video document
        await courses_videos_collection.delete_one({"_id": deleted_video_id})

        # Trigger GenerateSummariesAPI in background with same course_id
        background_tasks.add_task(GenerateSummariesAPI, request, token, course_id)

        # Delete video from Tencent VOD
        try:
            success = await delete_from_tencent_vod(file_id)
            if not success:
                logger.warning(f"Failed to delete video from Tencent: {file_id}")
        except Exception as e:
            logger.error(f"Error deleting video {file_id} from Tencent: {str(e)}")

        return {
            "success": True,
            "message": "Course video deleted successfully"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting course video {file_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to delete video: {str(e)}")
