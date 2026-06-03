# Skillobal Admin Backend — End-to-End Documentation

## Table of Contents
1. [Project Overview](#1-project-overview)
2. [Tech Stack](#2-tech-stack)
3. [Project Structure](#3-project-structure)
4. [Environment Configuration](#4-environment-configuration)
5. [Database Collections](#5-database-collections)
6. [Application Entry Point](#6-application-entry-point)
7. [Middleware Pipeline](#7-middleware-pipeline)
8. [Authentication](#8-authentication)
9. [API Modules & Endpoints](#9-api-modules--endpoints)
   - [Users](#91-users)
   - [Courses](#92-courses)
   - [Sliders](#93-sliders)
   - [Categories](#94-categories)
   - [Languages](#95-languages)
   - [Instructors](#96-instructors)
   - [Layout](#97-layout)
   - [Dashboard](#98-dashboard)
   - [Analytics](#99-analytics)
   - [Notifications](#910-notifications)
   - [Manual Content (Assignments)](#911-manual-content-assignments)
   - [AI Features](#912-ai-features)
10. [Helper Functions & Services](#10-helper-functions--services)
11. [CI/CD](#11-cicd)
12. [Running the Project](#12-running-the-project)
13. [Data Flow Diagrams](#13-data-flow-diagrams)

---

## 1. Project Overview

**Skillobal Admin Backend** is a FastAPI-based REST API that powers the admin panel for the Skillobal e-learning platform. It provides full CRUD management for courses, videos, categories, languages, sliders, layouts, users, notifications, and analytics. It also integrates AI-powered features for automatic video summarization and question generation using LangChain + OpenAI/Google Gemini/xAI models, and uses Tencent Cloud VOD for all media storage.

**Base URL:** `http://localhost:8003`  
**Docs:** `http://localhost:8003/docs`  
**Production Frontend:** `https://admin.skillobal.com`

---

## 2. Tech Stack

| Layer | Technology |
|---|---|
| Framework | FastAPI 0.118.0 |
| ASGI Server | Uvicorn 0.37.0 |
| Database | MongoDB (Motor async driver 3.7.1) |
| Auth | JWT (PyJWT 2.10.1, HS256) |
| Media Storage | Tencent Cloud VOD + COS |
| AI / LLM | LangChain 1.0.7, OpenAI GPT, Google Gemini, xAI Grok |
| Speech-to-Text | OpenAI Whisper (via audio_to_text) |
| PDF Processing | PyPDF2, reportlab |
| Video Processing | MoviePy, ffmpeg-python |
| Password Hashing | Passlib (argon2) |
| Settings | Pydantic-Settings + python-dotenv |
| CI/CD | GitHub Actions |

---

## 3. Project Structure

```
skillobal-admin-backend-main/
├── main.py                        # App entry point
├── requirements.txt
├── .env                           # Environment variables (not committed)
│
├── core/
│   ├── config.py                  # Pydantic settings classes
│   ├── database.py                # MongoDB collections
│   ├── env_loader.py              # Safe .env loader for AI keys
│   └── routes.py                  # Central API router aggregator
│
├── middleware/
│   ├── allowedHostsMiddleware.py  # Host whitelist check
│   ├── tokenAuthentication.py     # JWT decode + token_version validation
│   ├── checkUserExistsMiddleware.py # Admin/user existence check
│   └── assignmentStatusMiddleware.py # Auto-update is_assignment on mutations
│
├── user/                          # Admin user management
├── courses/                       # Course CRUD + video management
├── sliders/                       # Homepage slider management
├── categories/                    # Course categories
├── languages/                     # Course languages
├── instructors/                   # Instructor listing
├── layout/                        # Homepage section layouts
├── dashboard/                     # Dashboard statistics
├── analytics/                     # Platform analytics
├── notifications/                 # Admin notifications
├── manual_content/                # Manual assignment creation
├── ai_features/                   # AI summary + question generation
│
├── helper_function/
│   ├── apis_requests.py           # get_current_user dependency
│   ├── video_upload.py            # Tencent VOD video upload
│   ├── image_upload.py            # Tencent VOD image upload
│   ├── tokenCreator.py            # JWT token generator
│   ├── Creating_and_Verifing_Password.py  # Argon2 hash/verify
│   ├── assignment_status_updater.py
│   ├── response_formatter.py
│   └── ai_feature_helper_function/
│       ├── prompt_templates.py
│       ├── schema_definitions.py
│       ├── runnable_lambda.py
│       ├── mongodb_helper.py
│       ├── video_to_pdf_function.py
│       └── font/Poppins-Regular.ttf
│
├── documentation/                 # Inline API docs strings
├── data/                          # Temp AI processing files (auto-cleaned)
└── .github/workflows/summary.yml # GitHub Actions CI
```

---

## 4. Environment Configuration

All secrets are loaded from `.env` via Pydantic `BaseSettings`. Required variables:

```env
# MongoDB
MONGODB_URI=mongodb+srv://<user>:<password>@cluster.mongodb.net
DB_NAME=skillobal

# JWT
SUGAR_VALUE=<jwt_secret_key>

# Tencent Cloud VOD
TENCENT_SECRET_ID=<id>
TENCENT_SECRET_KEY=<key>
TENCENT_SUB_APP_ID=<sub_app_id>
TENCENT_REGION=<region>

# AI APIs
GOOGLE_API_KEY=<key>
LANGCHAIN_API_KEY=<key>
LANGCHAIN_PROJECT=<project_name>
LANGCHAIN_TRACING_V2=true
OPENAI_API_KEY=<key>          # optional
XAI_API_KEY=<key>             # optional
```

Settings are split into four classes in `core/config.py`:
- `DatabaseSettings` — MongoDB URI and DB name
- `JWTSettings` — JWT secret
- `TencentSettings` — Tencent Cloud credentials
- `AIFeatureSecrets` — LLM API keys

---

## 5. Database Collections

Defined in `core/database.py`:

| Collection | Purpose |
|---|---|
| `admins` | Admin accounts |
| `users` | Learner/Instructor accounts |
| `courses` | Course documents |
| `courses_videos` | Individual video documents |
| `course_intro_video` | Course intro video metadata |
| `courses_versions` | Course version history |
| `assignments` | AI-generated assignment documents |
| `questions` | Individual question documents |
| `Q&A` | Question & Answer collection |
| `categories` | Course categories |
| `languages` | Course languages |
| `instructors` | Instructor profiles |
| `layout` | Homepage section layouts |
| `sliders` | Homepage sliders |
| `notifications` | Admin notifications |
| `dashboard` | Dashboard cache |
| `testimonials` | User testimonials |
| `sponsors` | Sponsor data |
| `contact` | Contact form submissions |
| `mobile_otps` | Mobile OTP records |
| `email_otps` | Email OTP records |

---

## 6. Application Entry Point

`main.py` bootstraps the FastAPI app with:

1. **Lifespan context** — pings MongoDB on startup; closes connection on shutdown
2. **CORS** — allows `https://admin.skillobal.com` and `*` (restrict in production)
3. **Middleware stack** (applied in reverse order):
   - `AssignmentStatusMiddleware`
   - `CheckUserExistsMiddleware`
   - `AccessTokenAuthenticatorMiddleware`
   - `AllowedHostsMiddleware`
4. **Router** — mounts `api_router` from `core/routes.py`

```bash
# Start server
python main.py
# or
uvicorn main:app --host 0.0.0.0 --port 8003 --reload
```

---

## 7. Middleware Pipeline

Every request passes through 4 custom middlewares in this order:

### 7.1 AllowedHostsMiddleware
- Validates the `Host` header against a whitelist
- Currently set to `["*"]` (allow all)
- Returns `400` if host not allowed

### 7.2 AccessTokenAuthenticatorMiddleware
- Skips: `OPTIONS`, `/admin/login`, `/docs`, `/redoc`, `/openapi.json`
- Extracts `token` from request headers
- Decodes JWT using `SUGAR_VALUE` secret (HS256)
- Validates `token_version` against the `admins` collection to support token invalidation on password change
- Attaches `request.state.userId` and `request.state.otpId`
- Returns `401` for missing/expired/invalid tokens

### 7.3 CheckUserExistsMiddleware
- Same exclusion list as above
- Re-decodes token and checks that the user exists in `admins` or `users` collection
- Returns `404` if user not found
- Attaches `request.state.admin_id`

### 7.4 AssignmentStatusMiddleware
- Runs **after** the response is generated (post-processing)
- Only triggers on `POST`, `PUT`, `DELETE` with `2xx` responses
- Extracts a MongoDB ObjectId from the URL path
- If the path contains `video` or `assignment`, resolves the `course_id` from `courses_videos`
- Fires a background `asyncio.create_task` to call `update_assignment_status_for_course(course_id)`
- Keeps `is_assignment` field on course videos in sync automatically

---

## 8. Authentication

### Login Flow
```
POST /admin/login
Body: { "email": "admin@gmail.com", "password": "Admin12345" }

1. Find admin by email in admins collection
2. Verify password with argon2
3. Update last_login_at
4. Generate JWT: { id, token_version } signed with SUGAR_VALUE
5. Return { access_token, token_type: "bearer" }
```

### Token Usage
All protected endpoints require the token in the request **header**:
```
token: <jwt_token>
```

### Password Change
```
POST /admin/change-password
Body: { "old_password": "...", "new_password": "..." }
```
- Verifies old password
- Hashes new password with argon2
- Increments `token_version` in DB → invalidates all existing tokens

### Token Dependency
`get_current_user` in `helper_function/apis_requests.py` simply extracts the `token` header and passes it to route handlers. The actual validation is done in middleware.

---

## 9. API Modules & Endpoints

All routes are prefixed and grouped by tags in Swagger UI.

### 9.1 Users
**Prefix:** `/admin` | **Tag:** `Users`

| Method | Path | Description |
|---|---|---|
| `GET` | `/admin/users` | List all users (paginated) |
| `GET` | `/admin/users/details` | Get specific user details |
| `POST` | `/admin/login` | Admin login (public) |
| `POST` | `/admin/change-password` | Change admin password |

---

### 9.2 Courses
**Prefix:** `/admin` | **Tag:** `Courses`

| Method | Path | Description |
|---|---|---|
| `POST` | `/admin/courses/add` | Create new course with optional videos |
| `GET` | `/admin/courses/` | Get paginated course list with stats |
| `GET` | `/admin/coursesbyparam` | Get filtered courses (visible=true) |
| `GET` | `/admin/courses/{course_id}/details` | Get full course details |
| `GET` | `/admin/courses/get/{course_id}` | Get course details (alternate) |
| `PUT` | `/admin/courses/{course_id}/update` | Update course metadata + files |
| `PUT` | `/admin/courses/review` | Update course status/status_message |
| `DELETE` | `/admin/courses/{course_id}/delete` | Delete course + all media from Tencent |
| `POST` | `/admin/courses/{course_id}/videos/add` | Add videos to existing course |
| `PUT` | `/admin/courses/{course_id}/videos/{file_id}/update` | Update specific video |
| `DELETE` | `/admin/courses/{course_id}/videos/{file_id}/delete` | Delete specific video |
| `PUT` | `/admin/courses/{course_id}/visibility/toggle` | Toggle course visible true/false |
| `GET` | `/admin/videos/ai-content/{video_id}` | Get AI-generated content for video |
| `PUT` | `/admin/courses/update-assignment-status` | Manually sync is_assignment field |
| `GET` | `/admin/courses/versions/{course_id}` | Get course version history |
| `POST` | `/admin/courses/videos/reorder` | Reorder/swap videos in course |

#### Course Creation Flow
```
POST /admin/courses/add (multipart/form-data)

Required fields: title, description, category_id, language_id, visible, layout_id
Optional: skills, course_image_url, course_intro_video, rating, price, instructor_id,
          video_title, video_description, order, video_file[]

1. Upload each video file to Tencent VOD → get fileId + videoUrl
2. Create courses_videos documents
3. Upload course image to Tencent VOD
4. Upload intro video to Tencent VOD
5. Insert course document into courses collection
6. Create notification for new course
7. Link video documents to course via course_id
8. Queue background AI summary generation for all videos
9. Return success response
```

#### Toggle Visibility
```
PUT /admin/courses/{course_id}/visibility/toggle

Uses MongoDB atomic pipeline update:
{ "$set": { "visible": { "$not": "$visible" } } }

Returns: { success, message, data: { course_id, current_visible } }
```

---

### 9.3 Sliders
**Prefix:** `/admin/sliders` | **Tag:** `Sliders`

| Method | Path | Description |
|---|---|---|
| `POST` | `/admin/sliders/create` | Create new slider |
| `GET` | `/admin/sliders` | Get all sliders |
| `PUT` | `/admin/sliders/update/{slider_id}` | Update slider |
| `DELETE` | `/admin/sliders/delete/{slider_id}` | Delete slider |

---

### 9.4 Categories
**Prefix:** `/admin/categories` | **Tag:** `Categories`

| Method | Path | Description |
|---|---|---|
| `POST` | `/admin/categories/create` | Create category |
| `GET` | `/admin/categories/` | Get all categories |
| `PUT` | `/admin/categories/{category_id}/update` | Update category |
| `DELETE` | `/admin/categories/{category_id}/delete` | Delete category |

---

### 9.5 Languages
**Prefix:** `/admin/languages` | **Tag:** `Languages`

| Method | Path | Description |
|---|---|---|
| `POST` | `/admin/languages/create` | Create language |
| `GET` | `/admin/languages/` | Get all languages |
| `PUT` | `/admin/languages/{language_id}/update` | Update language |
| `DELETE` | `/admin/languages/{language_id}/delete` | Delete language |

---

### 9.6 Instructors
**Prefix:** `/admin/instructors` | **Tag:** `Instructors`

| Method | Path | Description |
|---|---|---|
| `GET` | `/admin/instructors/` | Get all instructors |

---

### 9.7 Layout
**Prefix:** `/admin/layout` | **Tag:** `Layout`

| Method | Path | Description |
|---|---|---|
| `POST` | `/admin/layout/create` | Create layout section |
| `GET` | `/admin/layout/` | Get all layouts |
| `PUT` | `/admin/layout/{layout_id}/update` | Update layout |
| `DELETE` | `/admin/layout/{layout_id}/delete` | Delete layout |

---

### 9.8 Dashboard
**Prefix:** `/admin` | **Tag:** `Dashboard`

| Method | Path | Description |
|---|---|---|
| `GET` | `/admin/dashboard` | Get dashboard home data |

**Query param:** `?type=Day|Yesterday|Week|Month|Year|All` (default: `All`)

**Response includes:**
- `statistics`: total_users, total_courses, visible_courses, hidden_courses, total_sliders, total_revenue
- `recent_users`: last 5 registered users
- `top_courses`: last 5 visible courses
- `section_layout`: active layouts with their visible courses

---

### 9.9 Analytics
**Prefix:** `/admin` | **Tag:** `Analytics`

| Method | Path | Description |
|---|---|---|
| `GET` | `/admin/total_analytics` | Platform-wide analytics with MoM % change |
| `GET` | `/admin/analytics/top-performing-courses` | Top 10 courses by rating |
| `GET` | `/admin/analytics/least-performing-courses` | Bottom 10 courses by rating |

**Analytics response fields:**
- `total_students`, `total_instructors`, `total_revenue`, `total_courses`
- `students_percentage`, `instructors_percentage`, `revenue_percentage`, `courses_percentage` — month-over-month percentage change

---

### 9.10 Notifications
**Prefix:** `/admin` | **Tag:** `Notifications`

| Method | Path | Description |
|---|---|---|
| `GET` | `/admin/notifications` | Get paginated notifications |
| `PUT` | `/admin/notifications/{notification_id}/read` | Mark notification as read |

**Query params for GET:** `?page=1&limit=10`

Notifications are auto-created when a new course is added via `create_course_notification`.

---

### 9.11 Manual Content (Assignments)
**Prefix:** `/manualAssignment` | **Tag:** `Manual Content`

| Method | Path | Description |
|---|---|---|
| `POST` | `/manualAssignment/create/{video_id}` | Create manual assignment for a video |
| `GET` | `/manualAssignment/get/{assignment_id}` | Get assignment content |
| `PUT` | `/manualAssignment/update/{assignment_id}` | Update assignment |
| `DELETE` | `/manualAssignment/delete` | Delete assignment and related data |

Manual assignments set `is_manual = True` on the video document, preventing AI from overwriting them.

---

### 9.12 AI Features
**Prefix:** `/Ai_Features` | **Tag:** `AI`

| Method | Path | Description |
|---|---|---|
| `POST` | `/Ai_Features/GenerateSummariesAPI` | Generate summaries for all unprocessed course videos |
| `POST` | `/Ai_Features/GenerateQuestionsAPI` | Generate questions for a specific video |

#### Summary Generation Flow (`GenerateSummariesAPI`)
```
Form: course_id

1. Fetch all videos for course in order
2. Find first video without an assignment document
3. Seed cumulative summary from last processed video
4. For each unprocessed video (in batches of 5):
   a. Download video from Tencent VOD URL
   b. Convert video → audio (MP3) via MoviePy
   c. Transcribe audio → text via Whisper
   d. Convert text → PDF via reportlab
   e. Split PDF into pages
   f. For each page: generate concise + detailed summary via OpenAI GPT
   g. Build cumulative summary across all pages
   h. Create/update assignment document in MongoDB
   i. Link assignment to courses_videos document
5. Phase 2: For videos with is_manual=False, regenerate questions
   using stored type counts from existing assignment
6. Cleanup all temp files
```

#### Question Generation Flow (`GenerateQuestionsAPI`)
```
Form: video_id, easy_mcq, easy_subjective, easy_truefalse, easy_fill,
      medium_mcq, medium_subjective, medium_truefalse, medium_fill,
      hard_mcq, hard_subjective, hard_truefalse, hard_fill, hinglish

1. Fetch video document → get assignment reference
2. Fetch assignment → verify cumulative_summary_up_to_here exists
3. Set is_manual = False on video
4. Initialize AI models (OpenAI GPT for all roles)
5. Run parallel question generation chains (2 models simultaneously)
6. Run question selection chain to pick best questions
7. Trim results to exact requested counts per type/difficulty
8. Delete old questions from questions collection
9. Insert new questions, update assignment.cumulative_questions
10. Insert assignment_id after video_id in courses.videos array
```

**AI Models Used:**
- Summary: `gpt-5.1-2025-11-13` (OpenAI)
- Cumulative Summary: `gpt-5.1-2025-11-13` (OpenAI)
- Question Generation: Parallel — `openai` + `anthropic` (both GPT-5.1)
- Question Selection: `gpt-5.1-2025-11-13` (OpenAI)

**Question Types:** `mcq`, `subjective`, `trueFalse`, `fill`  
**Difficulty Levels:** `easy`, `medium`, `hard`

---

## 10. Helper Functions & Services

### Tencent VOD — Video Upload (`helper_function/video_upload.py`)
- `upload_to_tencent_vod(file_content, filename)` — public async entry point
- Uses `ApplyUpload` → COS multipart upload → `CommitUpload` flow
- Supports files >5MB with multipart upload (up to 100 threads)
- 3 retry attempts with exponential backoff
- 1-hour timeout for large files
- Returns `{ file_id, video_url }`

Additional functions:
- `get_video_duration(file_id)` — fetches duration from Tencent VOD metadata
- `delete_from_tencent_vod(file_id)` — deletes media from VOD
- `extract_file_id_from_url(url)` — parses fileId from VOD URL

### Tencent VOD — Image Upload (`helper_function/image_upload.py`)
- `upload_image_to_tencent(image_content, filename)` — public async entry point
- Uploads image as a VOD media file (jpg/png)
- Falls back to cover upload if media upload fails
- Returns `{ file_id, image_url }`

### JWT Token Creator (`helper_function/tokenCreator.py`)
- Creates HS256 JWT with payload `{ id, token_version }`

### Password Utilities (`helper_function/Creating_and_Verifing_Password.py`)
- `hash_password(password)` — argon2 hash
- `verify_password(plain, hashed)` — argon2 verify

### Assignment Status Updater (`helper_function/assignment_status_updater.py`)
- `update_assignment_status_for_course(course_id)` — scans all videos in a course and updates `is_assignment` boolean field based on whether an assignment document exists

---

## 11. CI/CD

**File:** `.github/workflows/summary.yml`

Trigger: When a new GitHub Issue is opened

Steps:
1. Checkout repository
2. Run `actions/ai-inference@v1` to summarize the issue title + body using GitHub Models
3. Post the AI-generated summary as a comment on the issue

---

## 12. Running the Project

### Prerequisites
- Python 3.11+
- MongoDB Atlas or local MongoDB
- Tencent Cloud account with VOD enabled
- OpenAI API key

### Setup

```bash
# 1. Clone and enter directory
cd skillobal-admin-backend-main

# 2. Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Linux/Mac

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create .env file with all required variables (see Section 4)

# 5. Run the server
python main.py
# or
uvicorn main:app --host 0.0.0.0 --port 8003 --reload
```

### Access
- API: `http://localhost:8003`
- Swagger UI: `http://localhost:8003/docs`
- ReDoc: `http://localhost:8003/redoc`

---

## 13. Data Flow Diagrams

### Request Authentication Flow
```
Client Request
     │
     ▼
AllowedHostsMiddleware ──(host blocked)──► 400
     │
     ▼
AccessTokenAuthenticatorMiddleware
  ├── No token ──────────────────────────► 401
  ├── Expired token ─────────────────────► 401
  ├── Invalid token ─────────────────────► 401
  ├── token_version mismatch ────────────► 401
  └── Valid ─────────────────────────────► attach userId to request.state
     │
     ▼
CheckUserExistsMiddleware
  ├── User not found ─────────────────────► 404
  └── User exists ────────────────────────► attach admin_id to request.state
     │
     ▼
Route Handler
     │
     ▼
AssignmentStatusMiddleware (post-response)
  └── Trigger background is_assignment sync if mutation on course/video
```

### Course + Video Creation Flow
```
POST /admin/courses/add
     │
     ├── Upload video files ──► Tencent VOD ──► fileId + videoUrl
     │                                              │
     │                                              ▼
     │                                    courses_videos collection
     │
     ├── Upload course image ──► Tencent VOD ──► fileId + imageUrl
     ├── Upload intro video ──► Tencent VOD ──► fileId + videoUrl
     │
     ├── Insert course document ──► courses collection
     │
     ├── Create notification ──► notifications collection
     │
     ├── Link videos to course (update course_id on video docs)
     │
     └── Background task: AI Summary Generation
              │
              ▼
         Video ──► Audio ──► Text ──► PDF ──► Page Summaries
              │
              ▼
         Assignment document ──► assignments collection
              │
              ▼
         Questions ──► questions collection
```

### AI Summary + Question Pipeline
```
GenerateSummariesAPI (course_id)
     │
     ├── Fetch ordered videos from courses collection
     ├── Find first video without assignment
     │
     └── For each unprocessed video (batch of 5):
              │
              ├── Download from Tencent VOD URL
              ├── video_to_audio() ──► MP3
              ├── audio_to_text() ──► TXT (Whisper)
              ├── save_text_to_pdf() ──► PDF
              ├── split_pdf() ──► page PDFs
              │
              └── For each page:
                       │
                       └── OpenAI GPT ──► concise_summary + detailed_summary
                                │
                                └── Cumulative summary chain ──► combined_summary
              │
              ├── Create/Update assignment document
              ├── Link assignment to courses_videos
              │
              └── If is_manual=False: regenerate questions
                       │
                       ├── Parallel question generation (2x GPT models)
                       ├── Question selection (GPT picks best)
                       └── Save to questions collection
```
