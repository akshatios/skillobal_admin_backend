import uuid
import shutil
import asyncio
import html
from pathlib import Path
from datetime import datetime
from langchain_xai import ChatXAI
from core.config import ai_api_secrets
from core.env_loader import get_api_key
from langchain_openai import ChatOpenAI
from fastapi import Request, Form, Depends
from fastapi.responses import JSONResponse
from langchain_core.runnables import RunnableParallel
from langchain_google_genai import ChatGoogleGenerativeAI
from helper_function.apis_requests import get_current_user
from langchain_community.document_loaders import PyPDFLoader
from langchain_core.runnables.passthrough import RunnableAssign
from core.database import courses_collection, courses_videos_collection, assignments_collection, questions_collection
from helper_function.ai_feature_helper_function.runnable_lambda import extract_summary, extract_questions

from helper_function.ai_feature_helper_function.prompt_templates import (
    summary_prompt, 
    question_prompt_multi_model,
    cumulative_summary_prompt,
    question_selection_prompt
)

from helper_function.ai_feature_helper_function.schema_definitions import (
    summary_json_schema, 
    question_json_schema,
    cumulative_summary_json_schema
)
from helper_function.ai_feature_helper_function.video_to_pdf_function import (
    split_pdf, 
    audio_to_text,
    video_to_audio, 
    save_text_to_pdf,
    sanitize_question_dict
)
from helper_function.ai_feature_helper_function.mongodb_helper import (
    chunk_videos,
    cleanup_batch_files,
    download_video_from_url,
    create_assignment,
    update_assignment_summary,
    set_assignment_id_on_video,
    save_questions_to_collection,
    delete_questions_by_assignment,
    update_assignment_questions,
    get_question_type_counts_from_assignment,
    insert_assignment_id_after_video,
)
from bson import ObjectId
from typing import List, Dict, Any, Tuple, Optional


# ============================================================================
# UNCHANGED FUNCTIONS — do not modify
# ============================================================================

def init_models():
    """Initialize all AI models for parallel processing"""
    try:

        # Get API keys securely
        openai_key = get_api_key('OPENAI_API_KEY')
        xai_key = get_api_key('XAI_API_KEY')
        google_key = get_api_key('GOOGLE_API_KEY')
        
        # Summary generation model (single model)
        summary_model = ChatOpenAI(model="gpt-5.1-2025-11-13")
        
        # Cumulative summary generation model (single model)
        cumulative_summary_model = ChatOpenAI(model="gpt-5.1-2025-11-13")
        
        # Multiple models for question generation (parallel processing)
        # question_models = {
        #     "openai": ChatOpenAI(model="gpt-5.1-2025-11-13"),
        #     "xai": ChatXAI(model="grok-4-fast-reasoning"),
        #     "google": ChatGoogleGenerativeAI(model="gemini-2.5-flash")
        # }
        question_models = {
            "openai": ChatOpenAI(model="gpt-5.1-2025-11-13"),
            "anthropic": ChatOpenAI(model="gpt-5.1-2025-11-13"),
            # "xai": ChatOpenAI(model="gpt-5.1-2025-11-13", ),
            # "google": ChatOpenAI(model="gpt-5.1-2025-11-13", )
        }
        
        # Question selection model (best question picker)
        selection_model = ChatOpenAI(model="gpt-5.1-2025-11-13")

        # Structured outputs
        structured_summary_model = summary_model.with_structured_output(summary_json_schema)
        structured_cumulative_summary_model = cumulative_summary_model.with_structured_output(
            cumulative_summary_json_schema
        )
        structured_question_models = {
            name: model.with_structured_output(question_json_schema) 
            for name, model in question_models.items()
        }
        structured_selection_model = selection_model.with_structured_output(question_json_schema)
        return (
            structured_summary_model,
            structured_cumulative_summary_model,
            structured_question_models,
            structured_selection_model
        )
    except Exception as err:
        raise Exception(f"Model initialization failed: {err}")

async def paths():
    """Create all necessary directory paths"""
    try:
        base_dir = ai_api_secrets.BASE_DIR 
        request_id = str(uuid.uuid4())
        data_dir = base_dir / "data" / request_id
        
        all_paths = {
            "base_dir": base_dir,
            "data_dir": data_dir,
            "font_path": base_dir / "helper_function" / "ai_feature_helper_function" /"font" / "Poppins-Regular.ttf"
        }
        
        # Create base data directory
        await asyncio.to_thread(data_dir.mkdir, exist_ok=True, parents=True)
        
        return all_paths
    except Exception as err:
        raise Exception(f"Path creation failed: {err}")

async def create_batch_paths(base_data_dir: Path, batch_idx: int):
    """Create paths for a specific batch to isolate memory usage"""
    batch_dir = base_data_dir / f"batch_{batch_idx}"
    
    batch_paths = {
        "batch_dir": batch_dir,
        "input_video_dir": batch_dir / "input_video",
        "input_audio_dir": batch_dir / "input_audio",
        "input_text_dir": batch_dir / "input_text",
        "input_pdf_dir": batch_dir / "input_pdf",
        "split_pdf_dir": batch_dir / "split_pdf"
    }
    
    # Create all directories
    for path in batch_paths.values():
        await asyncio.to_thread(path.mkdir, exist_ok=True, parents=True)
    
    return batch_paths

async def pdf_loader(pdf_path: Path) -> str:
    """Load PDF and extract text"""
    try:
        loader = PyPDFLoader(str(pdf_path))
        docs = await loader.aload()
        return docs[0].page_content
    except Exception as err:
        raise Exception(f"PDF loading failed: {err}")

def create_summary_chain(structured_summary_model):
    """Create chain for page summary generation - NO question counts needed"""
    try:
        summary_chain = summary_prompt | structured_summary_model
        chain = RunnableAssign(RunnableParallel({"summary_output": summary_chain}))
        final_chain = chain | extract_summary
        return final_chain
    except Exception as err:
        raise Exception(f"Summary chain creation failed: {err}")

def create_question_generation_chain(structured_question_models):
    """Create parallel chain for question generation using multiple models"""
    try:
        # Create parallel chains for each model
        parallel_chains = {
            f"{name}_questions": question_prompt_multi_model | model
            for name, model in structured_question_models.items()
        }
        question_chain = RunnableAssign(RunnableParallel(parallel_chains))
        final_chain = question_chain | extract_questions
        return final_chain
    except Exception as err:
        raise Exception(f"Question generation chain creation failed: {err}")


def create_question_selection_chain(structured_selection_model):
    """Create chain for selecting best questions from multiple model outputs"""
    try:
        selection_chain = question_selection_prompt | structured_selection_model
        return selection_chain
    except Exception as err:
        raise Exception(f"Question selection chain creation failed: {err}")

def create_cumulative_summary_chain(structured_cumulative_summary_model):
    """Create chain for combining lecture summaries"""
    try:
        cumulative_chain = cumulative_summary_prompt | structured_cumulative_summary_model
        return cumulative_chain
    except Exception as err:
        raise Exception(f"Cumulative summary chain creation failed: {err}")

async def process_single_page(
    page_num: int,
    split_pdf_dir: Path,
    previous_pages_summary: str,
    summary_chain
) -> tuple:
    """
    Process a single PDF page to generate summary.
    NO question counts needed - summary is independent of questions.
    """
    try:
        current_page_number = page_num + 1
        pdf_name = split_pdf_dir / f"page_{current_page_number}.pdf"
        page_text = await pdf_loader(pdf_name)
        
        # Summary generation does NOT need question counts
        result = await summary_chain.ainvoke({
            "page_text": page_text,
            "cumulative_concise_summary": previous_pages_summary
        })
        
        concise_summary = result["concise_page_summary"]
        detailed_summary = result["detail_page_summary"]
        
        # Format summaries with page numbers
        formatted_concise = f"\n\n#### Page {current_page_number}:\n{concise_summary}\n"
        formatted_detailed = f"\n\n#### Page {current_page_number}:\n{detailed_summary}\n"
        
        return formatted_concise, formatted_detailed
    except Exception as err:
        raise Exception(f"Page processing failed for page {page_num}: {err}")

# ============================================================================
# CHANGED: generate_questions_for_lecture
# Now accepts 12 type+difficulty count params instead of 3.
# Returns dict with easy/medium/hard arrays (each item has question_type field).
# ============================================================================

async def generate_questions_for_lecture(
    lecture_summary: str,
    question_generation_chain,
    question_selection_chain,
    easy_mcq: int,
    easy_subjective: int,
    easy_truefalse: int,
    easy_fill: int,
    medium_mcq: int,
    medium_subjective: int,
    medium_truefalse: int,
    medium_fill: int,
    hard_mcq: int,
    hard_subjective: int,
    hard_truefalse: int,
    hard_fill: int,
) -> Dict[str, List[Dict]]:
    """
    Generate questions using multiple models and select the best ones.
    Returns dict with keys: easy_difficult_questions, medium_difficult_questions, hard_difficult_questions.
    Each question object includes question_type field.
    """
    try:
        prompt_inputs = {
            "lecture_summary": lecture_summary,
            "easy_mcq": easy_mcq,
            "easy_subjective": easy_subjective,
            "easy_truefalse": easy_truefalse,
            "easy_fill": easy_fill,
            "medium_mcq": medium_mcq,
            "medium_subjective": medium_subjective,
            "medium_truefalse": medium_truefalse,
            "medium_fill": medium_fill,
            "hard_mcq": hard_mcq,
            "hard_subjective": hard_subjective,
            "hard_truefalse": hard_truefalse,
            "hard_fill": hard_fill,
        }

        all_model_questions = await question_generation_chain.ainvoke(prompt_inputs)
        all_model_questions_sanitized = sanitize_question_dict(all_model_questions)

        # Selection model also needs all 12 counts
        selection_inputs = {
            **prompt_inputs,
            "all_model_questions": all_model_questions_sanitized,
        }

        best_questions = await question_selection_chain.ainvoke(selection_inputs)
        best_questions_sanitized = sanitize_question_dict(best_questions)

        # Trim to exact counts (safety measure) — filter by question_type per difficulty
        best_questions_sanitized["easy_difficult_questions"] = _trim_by_type(
            best_questions_sanitized.get("easy_difficult_questions", []),
            easy_mcq, easy_subjective, easy_truefalse, easy_fill
        )
        best_questions_sanitized["medium_difficult_questions"] = _trim_by_type(
            best_questions_sanitized.get("medium_difficult_questions", []),
            medium_mcq, medium_subjective, medium_truefalse, medium_fill
        )
        best_questions_sanitized["hard_difficult_questions"] = _trim_by_type(
            best_questions_sanitized.get("hard_difficult_questions", []),
            hard_mcq, hard_subjective, hard_truefalse, hard_fill
        )

        return best_questions_sanitized

    except Exception as err:
        raise Exception(f"Question generation failed: {err}")

async def process_single_video(
    video_doc: dict,
    video_idx_in_batch: int,
    global_video_idx: int,
    batch_paths: dict,
    font_path: Path,
    summary_chain,
    hinglish: bool
) -> tuple:
    """
    Process a single video to generate summaries.
    NO question counts needed - summary generation is independent.
    """
    try:
        video_id = str(video_doc["_id"])
        video_url = video_doc.get("videoUrl")
        video_title = video_doc.get("video_title", f"Video {global_video_idx + 1}")
        
        if not video_url:
            raise Exception(f"No videoUrl found for video {video_title}")
        
        # Download video
        video_target = batch_paths["input_video_dir"] / f"video_{video_idx_in_batch}.mp4"
        await download_video_from_url(video_url, video_target)
        
        # Convert to audio
        audio_target = batch_paths["input_audio_dir"] / f"video_{video_idx_in_batch}.mp3"
        await video_to_audio(video_target, output_path=audio_target)
        
        # Transcribe
        text_file_path = batch_paths["input_text_dir"] / f"video_{video_idx_in_batch}.txt"
        await audio_to_text(
            path=audio_target,
            text_file_path=text_file_path,
            hinglish=hinglish
        )
        
        # Convert to PDF
        pdf_path = batch_paths["input_pdf_dir"] / f"video_{video_idx_in_batch}.pdf"
        await save_text_to_pdf(
            text_file_path=text_file_path,
            output_path=pdf_path,
            font_path=font_path
        )
        
        # Split PDF into pages
        video_split_dir = batch_paths["split_pdf_dir"] / f"video_{video_idx_in_batch}"
        await asyncio.to_thread(video_split_dir.mkdir, parents=True, exist_ok=True)
        total_pages = await split_pdf(pdf_path, video_split_dir)
        
        # Process each page
        cumulative_concise = ""
        cumulative_detailed = ""
        
        for page_num in range(total_pages):
            concise, detailed = await process_single_page(
                page_num=page_num,
                split_pdf_dir=video_split_dir,
                previous_pages_summary=cumulative_concise,
                summary_chain=summary_chain
            )
            cumulative_concise += concise
            cumulative_detailed += detailed
        
        return video_id, video_title, cumulative_concise, cumulative_detailed
        
    except Exception as err:
        raise Exception(f"Video processing failed for {video_doc.get('video_title', 'unknown')}: {err}")

async def cleanup(all_paths):
    try:
        if all_paths["data_dir"].exists():
            await asyncio.to_thread(shutil.rmtree, all_paths["data_dir"])
    except Exception as err:
        pass  # Ignore cleanup errors

# ============================================================================
# CHANGED: fetch_course_videos_for_summary
# Now checks courses_videos.assignment field (not ai_generated_content)
# ============================================================================

async def fetch_course_videos_for_summary(
    course_id: str,
    courses_collection,
    courses_videos_collection
) -> Tuple[List[Dict[str, Any]], List[str], Optional[Dict[str, Any]], int]:
    """
    Fetch all videos for a course IN ORDER and find the first one missing an assignment.

    A video needs summary if its courses_videos document has NO 'assignment' field.

    Returns:
        Tuple of:
        - List of ALL video documents (in order from courses.videos array)
        - List of skipped non-ObjectId entries
        - Last video WITH an assignment (or None)
        - Index of first video WITHOUT an assignment (-1 if all have one)
    """
    try:
        # Step 1: Find course document
        course_doc = await courses_collection.find_one({"_id": ObjectId(course_id)})
        
        if not course_doc:
            raise Exception(f"Course not found with ID: {course_id}")
        
        # Step 2: Get videos array from course document
        videos_array = course_doc.get("videos", [])
        
        if not videos_array:
            raise Exception(f"No videos array found for course ID: {course_id}")
        
        # Step 3: Filter only ObjectId entries and track skipped items
        valid_video_ids = []
        skipped_items = []
        
        for item in videos_array:
            if isinstance(item, ObjectId):
                valid_video_ids.append(item)
            else:
                skipped_items.append(str(item))
        
        if not valid_video_ids:
            raise Exception(f"No valid video ObjectIds found for course ID: {course_id}")
        
        # Step 4: Fetch video documents ONE BY ONE in the correct order
        # This preserves the order from the videos array without relying on "order" field
        sorted_videos = []
        for video_id in valid_video_ids:
            video_doc = await courses_videos_collection.find_one({"_id": video_id})
            if video_doc:
                sorted_videos.append(video_doc)
        
        if not sorted_videos:
            raise Exception(f"No video documents found for course ID: {course_id}")

        # CHANGED: check 'assignment' field instead of 'ai_generated_content'
        first_without_assignment_idx = -1
        last_with_assignment = None

        for idx, video in enumerate(sorted_videos):
            has_assignment = video.get("assignment") is not None

            if not has_assignment:
                if first_without_assignment_idx == -1:
                    first_without_assignment_idx = idx
            else:
                if first_without_assignment_idx == -1:
                    last_with_assignment = video

        return sorted_videos, skipped_items, last_with_assignment, first_without_assignment_idx

    except Exception as err:
        raise Exception(f"Failed to fetch course videos: {err}")

def _trim_by_type(questions: List[Dict], mcq: int, subjective: int, truefalse: int, fill: int) -> List[Dict]:
    """
    Keep only up to the requested count for each question_type within a difficulty bucket.
    Returns a flat list preserving original order but capped per type.
    """
    counts = {"mcq": 0, "subjective": 0, "trueFalse": 0, "fill": 0}
    limits = {"mcq": mcq, "subjective": subjective, "trueFalse": truefalse, "fill": fill}
    result = []
    for q in questions:
        q_type = q.get("question_type")
        if q_type in counts and counts[q_type] < limits[q_type]:
            result.append(q)
            counts[q_type] += 1
    return result


# ============================================================================
# NEW HELPER: save questions and link to assignment
# ============================================================================

async def save_questions_for_assignment(
    assignment_id: str,
    course_id: str,
    lecture_id: str,
    best_questions: Dict[str, List[Dict]],
    questions_collection,
    assignments_collection
) -> None:
    """
    1. Delete old questions linked to this assignment from questions collection.
    2. Insert new question documents into questions collection.
    3. Update assignment.cumulative_questions with new ObjectIds.
    """
    # Step 1: Delete old questions
    await delete_questions_by_assignment(assignment_id, questions_collection)

    # Step 2: Insert new questions per difficulty
    easy_ids = await save_questions_to_collection(
        question_dicts=best_questions.get("easy_difficult_questions", []),
        assignment_id=assignment_id,
        course_id=course_id,
        lecture_id=lecture_id,
        difficulty="easy",
        questions_collection=questions_collection
    )
    medium_ids = await save_questions_to_collection(
        question_dicts=best_questions.get("medium_difficult_questions", []),
        assignment_id=assignment_id,
        course_id=course_id,
        lecture_id=lecture_id,
        difficulty="medium",
        questions_collection=questions_collection
    )
    hard_ids = await save_questions_to_collection(
        question_dicts=best_questions.get("hard_difficult_questions", []),
        assignment_id=assignment_id,
        course_id=course_id,
        lecture_id=lecture_id,
        difficulty="hard",
        questions_collection=questions_collection
    )

    # Step 3: Update assignment document
    await update_assignment_questions(
        assignment_id=assignment_id,
        easy_ids=easy_ids,
        medium_ids=medium_ids,
        hard_ids=hard_ids,
        assignments_collection=assignments_collection
    )


# ============================================================================
# API 1: SUMMARY GENERATION API
# ============================================================================

async def generate_summaries_for_course(course_id: str):
    all_paths = None
    try:
        (
            all_videos,
            skipped_items,
            last_video_with_assignment,
            first_idx_without_assignment
        ) = await fetch_course_videos_for_summary(
            course_id=course_id,
            courses_collection=courses_collection,
            courses_videos_collection=courses_videos_collection
        )
        
        if not all_videos:
            return JSONResponse(
                content={"message": "No valid video ObjectIds found for this course"},
                status_code=200
            )

        if first_idx_without_assignment == -1:
            return JSONResponse(
                content={
                    "message": "All videos already have assignments generated",
                    "total_videos": len(all_videos),
                },
                status_code=200
            )

        # Seed starting cumulative summary from the last video that already has an assignment
        if last_video_with_assignment:
            last_assignment_id = str(last_video_with_assignment.get("assignment"))
            last_assignment_doc = await assignments_collection.find_one({"_id": ObjectId(last_assignment_id)})
            starting_cumulative_summary = last_assignment_doc.get("cumulative_summary_up_to_here", "") if last_assignment_doc else ""
        else:
            starting_cumulative_summary = ""

        videos_to_process = all_videos[first_idx_without_assignment:]
        video_batches = chunk_videos(videos_to_process, batch_size=5)

        all_paths = await paths()
        (
            summary_model,
            cumulative_summary_model,
            question_models,
            selection_model
        ) = init_models()

        summary_chain = create_summary_chain(summary_model)
        cumulative_summary_chain = create_cumulative_summary_chain(cumulative_summary_model)

        current_cumulative_summary = starting_cumulative_summary
        total_videos_processed = 0
        processed_video_ids = []
        # CHANGED: track assignment_id per video for Phase 2
        videos_needing_questions = []

        start_global_idx = first_idx_without_assignment

        # ====================================================================
        # PHASE 1: GENERATE SUMMARIES, CREATE/UPDATE ASSIGNMENT DOCUMENTS
        # ====================================================================

        for batch_idx, batch_videos in enumerate(video_batches):
            batch_paths = await create_batch_paths(all_paths["data_dir"], batch_idx)
            batch_cleanup_paths = [batch_paths["batch_dir"]]

            try:
                for video_idx_in_batch, video_doc in enumerate(batch_videos):
                    global_video_idx = start_global_idx + total_videos_processed
                    video_id = str(video_doc["_id"])

                    # hinglish: try to get from existing assignment if any, else False
                    existing_assignment_id = video_doc.get("assignment")
                    hinglish = False
                    if existing_assignment_id:
                        existing_assignment = await assignments_collection.find_one(
                            {"_id": ObjectId(str(existing_assignment_id))}
                        )
                        hinglish = existing_assignment.get("hinglish", False) if existing_assignment else False

                    _, _, concise_summary, detailed_summary = await process_single_video(
                        video_doc=video_doc,
                        video_idx_in_batch=video_idx_in_batch,
                        global_video_idx=global_video_idx,
                        batch_paths=batch_paths,
                        font_path=all_paths["font_path"],
                        summary_chain=summary_chain,
                        hinglish=hinglish
                    )

                    if current_cumulative_summary == "":
                        cumulative_summary_up_to_here = concise_summary
                        current_cumulative_summary = concise_summary
                    else:
                        cumulative_result = await cumulative_summary_chain.ainvoke({
                            "previous_lectures_summary": current_cumulative_summary,
                            "new_lecture_summary": concise_summary,
                            "lecture_number": global_video_idx + 1
                        })
                        cumulative_summary_up_to_here = cumulative_result["combined_summary"]
                        current_cumulative_summary = cumulative_summary_up_to_here

                    current_time = datetime.now()
                    summary_data = {
                        "concise_summary": concise_summary,
                        "detailed_summary": detailed_summary,
                        "cumulative_summary_up_to_here": cumulative_summary_up_to_here,
                        "processed_at": current_time
                    }

                    # CHANGED: create or update assignment document
                    if existing_assignment_id is None:
                        # New video — create assignment, link to courses_videos
                        new_assignment_id = await create_assignment(
                            course_id=course_id,
                            lecture_id=video_id,
                            summary_data=summary_data,
                            assignments_collection=assignments_collection
                        )
                        await set_assignment_id_on_video(
                            video_id=video_id,
                            assignment_id=new_assignment_id,
                            courses_videos_collection=courses_videos_collection
                        )
                        assignment_id_str = new_assignment_id
                    else:
                        # Existing video — just update summaries, leave questions intact
                        assignment_id_str = str(existing_assignment_id)
                        await update_assignment_summary(
                            assignment_id=assignment_id_str,
                            summary_data=summary_data,
                            assignments_collection=assignments_collection
                        )

                    processed_video_ids.append(video_id)

                    # CHANGED: check is_manual and existing question counts per type
                    is_manual = video_doc.get("is_manual")
                    if is_manual is False:
                        type_counts = await get_question_type_counts_from_assignment(
                            assignment_id=assignment_id_str,
                            assignments_collection=assignments_collection,
                            questions_collection=questions_collection
                        )
                        # Only queue if questions actually exist
                        if type_counts is not None:
                            videos_needing_questions.append({
                                "video_id": video_id,
                                "assignment_id": assignment_id_str,
                                "course_id": course_id,
                                "type_counts": type_counts   # {easy: {mcq:n,...}, medium:..., hard:...}
                            })

                    total_videos_processed += 1

            finally:
                await cleanup_batch_files(batch_cleanup_paths)

        # ====================================================================
        # PHASE 2: REGENERATE QUESTIONS FOR VIDEOS WITH is_manual=False
        # ====================================================================

        questions_regenerated_count = 0
        question_regeneration_errors = []

        if videos_needing_questions:
            question_generation_chain = create_question_generation_chain(question_models)
            question_selection_chain = create_question_selection_chain(selection_model)

            for video_info in videos_needing_questions:
                try:
                    assignment_id = video_info["assignment_id"]
                    type_counts = video_info["type_counts"]

                    # Fetch updated assignment to get new summaries
                    assignment_doc = await assignments_collection.find_one({"_id": ObjectId(assignment_id)})
                    if not assignment_doc:
                        raise Exception("Assignment not found after summary generation")

                    cumulative_summary = assignment_doc.get("cumulative_summary_up_to_here", "")
                    if not cumulative_summary:
                        raise Exception("cumulative_summary_up_to_here missing from assignment")

                    # Build counts from stored type_counts
                    easy_counts = type_counts["easy"]
                    medium_counts = type_counts["medium"]
                    hard_counts = type_counts["hard"]

                    # Skip if total is 0 (shouldn't happen due to earlier check, but safety)
                    total = sum(easy_counts.values()) + sum(medium_counts.values()) + sum(hard_counts.values())
                    if total == 0:
                        continue

                    best_questions = await generate_questions_for_lecture(
                        lecture_summary=cumulative_summary,
                        question_generation_chain=question_generation_chain,
                        question_selection_chain=question_selection_chain,
                        easy_mcq=easy_counts["mcq"],
                        easy_subjective=easy_counts["subjective"],
                        easy_truefalse=easy_counts["trueFalse"],
                        easy_fill=easy_counts["fill"],
                        medium_mcq=medium_counts["mcq"],
                        medium_subjective=medium_counts["subjective"],
                        medium_truefalse=medium_counts["trueFalse"],
                        medium_fill=medium_counts["fill"],
                        hard_mcq=hard_counts["mcq"],
                        hard_subjective=hard_counts["subjective"],
                        hard_truefalse=hard_counts["trueFalse"],
                        hard_fill=hard_counts["fill"],
                    )

                    await save_questions_for_assignment(
                        assignment_id=assignment_id,
                        course_id=video_info["course_id"],
                        lecture_id=video_info["video_id"],
                        best_questions=best_questions,
                        questions_collection=questions_collection,
                        assignments_collection=assignments_collection
                    )

                    questions_regenerated_count += 1

                except Exception as e:
                    question_regeneration_errors.append({
                        "video_id": video_info["video_id"],
                        "error": str(e)
                    })

        await cleanup(all_paths)

        return JSONResponse(
            content={
                "message": "Summary generation completed successfully",
                "course_id": course_id,
                "total_videos_in_course": len(all_videos),
                "summaries_generated": total_videos_processed,
                "processed_video_ids": processed_video_ids,
                "started_from_index": first_idx_without_assignment,
                "questions_regenerated": questions_regenerated_count,
                "question_regeneration_errors": question_regeneration_errors if question_regeneration_errors else None,
                "skipped_items": skipped_items if skipped_items else None
            },
            status_code=200
        )

    except Exception as err:
        try:
            if all_paths:
                await cleanup(all_paths)
        except:
            pass
        error_message = html.unescape(str(err))
        return JSONResponse(
            content={"message": f"Summary generation failed: {error_message}"},
            status_code=500
        )


async def GenerateSummariesAPI(
    request: Request,
    token: str = Depends(get_current_user),
    course_id: str = Form(...)
):
    """
    API 1: Generate summaries for all videos that need them.
    """
    return await generate_summaries_for_course(course_id)


# ============================================================================
# API 2: QUESTION GENERATION API
# ============================================================================

async def GenerateQuestionsAPI(
    request: Request,
    token: str = Depends(get_current_user),
    video_id: str = Form(...),
    # CHANGED: 12 type+difficulty count params
    easy_mcq: int = Form(...),
    easy_subjective: int = Form(...),
    easy_truefalse: int = Form(...),
    easy_fill: int = Form(...),
    medium_mcq: int = Form(...),
    medium_subjective: int = Form(...),
    medium_truefalse: int = Form(...),
    medium_fill: int = Form(...),
    hard_mcq: int = Form(...),
    hard_subjective: int = Form(...),
    hard_truefalse: int = Form(...),
    hard_fill: int = Form(...),
    hinglish: bool = Form(...)
):
    """
    API 2: Generate questions for a specific video.

    LOGIC:
    1. Get courses_videos document using video_id
    2. Get assignment document via courses_videos.assignment
    3. Verify assignment has summaries
    4. Set is_manual = False on courses_videos document
    5. Generate questions from cumulative_summary_up_to_here
    6. Delete old questions, save new ones to questions collection
    7. Update assignment.cumulative_questions with new ObjectIds
    """
    try:
        # Validation
        all_counts = [
            easy_mcq, easy_subjective, easy_truefalse, easy_fill,
            medium_mcq, medium_subjective, medium_truefalse, medium_fill,
            hard_mcq, hard_subjective, hard_truefalse, hard_fill
        ]
        if any(c < 0 for c in all_counts):
            return JSONResponse(
                content={"message": "Question counts must be non-negative"},
                status_code=400
            )
        if sum(all_counts) == 0:
            return JSONResponse(
                content={"message": "Total number of questions must be greater than 0"},
                status_code=400
            )

        # Get courses_videos document
        video_doc = await courses_videos_collection.find_one({"_id": ObjectId(video_id)})
        if not video_doc:
            return JSONResponse(
                content={"message": f"Video not found with ID: {video_id}"},
                status_code=404
            )

        # CHANGED: get assignment from courses_videos.assignment field
        assignment_ref = video_doc.get("assignment")
        if not assignment_ref:
            return JSONResponse(
                content={
                    "message": "Video does not have an assignment. Please run Summary API first.",
                    "video_id": video_id
                },
                status_code=400
            )

        assignment_id = str(assignment_ref)
        assignment_doc = await assignments_collection.find_one({"_id": ObjectId(assignment_id)})
        if not assignment_doc:
            return JSONResponse(
                content={"message": f"Assignment document not found for video {video_id}"},
                status_code=404
            )

        # Verify summaries exist
        cumulative_summary = assignment_doc.get("cumulative_summary_up_to_here")
        if not cumulative_summary:
            return JSONResponse(
                content={
                    "message": "Assignment does not have summaries. Please run Summary API first.",
                    "video_id": video_id
                },
                status_code=400
            )

        course_id = str(assignment_doc.get("course_id", ""))

        # Set is_manual = False
        await courses_videos_collection.update_one(
            {"_id": ObjectId(video_id)},
            {"$set": {"is_manual": False}}
        )

        # Initialize models and chains
        (_, _, question_models, selection_model) = init_models()
        question_generation_chain = create_question_generation_chain(question_models)
        question_selection_chain = create_question_selection_chain(selection_model)

        # Generate questions from cumulative_summary_up_to_here
        best_questions = await generate_questions_for_lecture(
            lecture_summary=cumulative_summary,
            question_generation_chain=question_generation_chain,
            question_selection_chain=question_selection_chain,
            easy_mcq=easy_mcq,
            easy_subjective=easy_subjective,
            easy_truefalse=easy_truefalse,
            easy_fill=easy_fill,
            medium_mcq=medium_mcq,
            medium_subjective=medium_subjective,
            medium_truefalse=medium_truefalse,
            medium_fill=medium_fill,
            hard_mcq=hard_mcq,
            hard_subjective=hard_subjective,
            hard_truefalse=hard_truefalse,
            hard_fill=hard_fill,
        )

        # Delete old questions + save new ones + update assignment
        await save_questions_for_assignment(
            assignment_id=assignment_id,
            course_id=course_id,
            lecture_id=video_id,
            best_questions=best_questions,
            questions_collection=questions_collection,
            assignments_collection=assignments_collection
        )

        # Insert assignment_id string after video_id in courses.videos array
        await insert_assignment_id_after_video(
            video_id=video_id,
            assignment_id=assignment_id,
            courses_collection=courses_collection
        )

        return JSONResponse(
            content={
                "message": "Questions generated successfully",
                "video_id": video_id,
                "assignment_id": assignment_id,
                "questions_generated": {
                    "easy": {
                        "mcq": easy_mcq,
                        "subjective": easy_subjective,
                        "truefalse": easy_truefalse,
                        "fill": easy_fill,
                        "total": easy_mcq + easy_subjective + easy_truefalse + easy_fill
                    },
                    "medium": {
                        "mcq": medium_mcq,
                        "subjective": medium_subjective,
                        "truefalse": medium_truefalse,
                        "fill": medium_fill,
                        "total": medium_mcq + medium_subjective + medium_truefalse + medium_fill
                    },
                    "hard": {
                        "mcq": hard_mcq,
                        "subjective": hard_subjective,
                        "truefalse": hard_truefalse,
                        "fill": hard_fill,
                        "total": hard_mcq + hard_subjective + hard_truefalse + hard_fill
                    },
                    "grand_total": sum(all_counts)
                },
                "hinglish": hinglish
            },
            status_code=200
        )

    except Exception as err:
        error_message = html.unescape(str(err))
        return JSONResponse(
            content={"message": f"Question generation failed: {error_message}"},
            status_code=500
        )