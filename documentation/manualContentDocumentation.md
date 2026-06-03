# Manual Content Generation Feature

## Overview
This feature allows you to manually add questions and content for videos, similar to how AI features work but with manual input.

## API Endpoints

### 1. Add Manual Content
**POST** `/Manual_Content/add`

**Form Data:**
- `video_id`: String (ObjectId of the video)
- `easy_questions`: JSON string (array of easy questions)
- `medium_questions`: JSON string (array of medium questions)  
- `hard_questions`: JSON string (array of hard questions)

**Example Request:**
```json
{
  "video_id": "60f7b3b3b3b3b3b3b3b3b3b3",
  "easy_questions": "[{\"question_type\":\"trueFalse\",\"question\":\"Is this a true/false question?\",\"options\":[\"True\",\"False\"],\"correct_answer\":\"True\",\"answer_explanation\":\"This is indeed a true/false question.\"}]",
  "medium_questions": "[{\"question_type\":\"mcq\",\"question\":\"What is 2+2?\",\"options\":[\"3\",\"4\",\"5\",\"6\"],\"correct_answer\":\"4\",\"answer_explanation\":\"2+2 equals 4.\"}]",
  "hard_questions": "[{\"question_type\":\"fill\",\"question\":\"Complete: The capital of India is ____\",\"options\":null,\"correct_answer\":\"New Delhi\",\"answer_explanation\":\"New Delhi is the capital of India.\"}]"
}
```

### 2. Get Manual Content
**GET** `/Manual_Content/get/{video_id}`

**Response:**
```json
{
  "message": "Manual content retrieved successfully",
  "video_id": "60f7b3b3b3b3b3b3b3b3b3b3",
  "video_title": "Sample Video",
  "manual_generated_content": {
    "cumulative_questions": {
      "easy_difficult_questions": [...],
      "medium_difficult_questions": [...],
      "hard_difficult_questions": [...]
    },
    "created_at": "2024-01-01T00:00:00",
    "updated_at": "2024-01-01T00:00:00"
  }
}
```

### 3. Update Manual Content
**PUT** `/Manual_Content/update`

Same parameters as add, but updates existing content.

### 4. Delete Manual Content
**DELETE** `/Manual_Content/delete`

**Form Data:**
- `video_id`: String (ObjectId of the video)

## Question Types Supported

1. **trueFalse**: Must have exactly 2 options
2. **mcq**: Must have at least 2 options
3. **fill**: Can have null options

## Required Fields for Each Question

- `question_type`: "trueFalse" | "mcq" | "fill"
- `question`: String (the question text)
- `options`: Array of strings (or null for fill type)
- `correct_answer`: String (the correct answer)
- `answer_explanation`: String (explanation of the answer)

## Database Structure

The manual content is stored in the `courses_videos_collection` under the field `manual_generated_content`:

```json
{
  "_id": ObjectId("..."),
  "video_title": "Sample Video",
  "manual_generated_content": {
    "cumulative_questions": {
      "easy_difficult_questions": [...],
      "medium_difficult_questions": [...], 
      "hard_difficult_questions": [...]
    },
    "created_at": ISODate("..."),
    "updated_at": ISODate("...")
  }
}
```

## Usage Example with curl

```bash
# Add manual content
curl -X POST "http://localhost:8000/Manual_Content/add" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -F "video_id=60f7b3b3b3b3b3b3b3b3b3b3" \
  -F 'easy_questions=[{"question_type":"trueFalse","question":"Sample question?","options":["True","False"],"correct_answer":"True","answer_explanation":"Sample explanation"}]' \
  -F 'medium_questions=[{"question_type":"mcq","question":"What is 2+2?","options":["3","4","5"],"correct_answer":"4","answer_explanation":"Basic math"}]' \
  -F 'hard_questions=[{"question_type":"fill","question":"Capital of India is ____","options":null,"correct_answer":"New Delhi","answer_explanation":"New Delhi is the capital"}]'

# Get manual content
curl -X GET "http://localhost:8000/Manual_Content/get/60f7b3b3b3b3b3b3b3b3b3b3" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

## Error Handling

The API includes comprehensive validation:
- Video ID format validation
- JSON parsing validation
- Question structure validation
- Question type validation
- Options validation based on question type

All errors return appropriate HTTP status codes and descriptive error messages.