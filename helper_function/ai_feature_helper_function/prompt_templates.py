# from langchain_core.prompts import PromptTemplate

# # Template for page summary generation - NO QUESTION COUNTS NEEDED
# # Summary generation is independent of questions
# summary_prompt = PromptTemplate(
#     input_variables=["page_text", "cumulative_concise_summary"],
#     template=r"""
# Analyze this educational lecture transcript page with STRICT ADHERENCE TO VISIBLE CONTENT ONLY to generate a DETAILED PAGE SUMMARY and a CONCISE PAGE SUMMARY.

# # DETAILED PAGE SUMMARY
# Structure your summary under these Markdown headers:

# ### Key Topics
# - List the main subjects or themes introduced on this page
# - If none: "No new topics introduced"

# ### Definitions & Terminology
# - Capture any formal definitions, technical terms, or jargon explicitly defined
# - Include formal notations if definitions are mathematically presented
# - If none: "No definitions or technical terms introduced"

# ### Explanations & Concepts
# - Summarize each concept or idea as explained, using the lecturer's own wording as closely as possible
# - Include any step-by-step reasoning, derivations, or pedagogical points
# - If none: "No detailed explanations on this page"

# ### Examples & Illustrations
# - Describe any example problems, case studies, analogies, or illustrative anecdotes given
# - If none: "No examples or illustrations provided"

# ### Important Details & Emphases
# - Note any crucial facts, caveats, or emphases (e.g., "Remember that...", "It's important not to...")
# - If none: "No critical details emphasized"

# ### Visual Aids
# - Descriptions of figures/diagrams using ONLY captions/text references
# - If none: "No visual aids referenced"

# **Absolute Prohibitions:**
# 1. Do NOT introduce any information not explicitly in the CURRENT PAGE CONTENT
# 2. Do NOT infer the lecturer's intent or add personal commentary
# 3. Do NOT paraphrase examples beyond what is directly stated
# 4. Do NOT reference anything beyond this page's content
# 5. Do NOT create summary in language other than English
# 6. Keep summary concise but comprehensive (max 800 words)

# # CONCISE PAGE SUMMARY

# **Construction Rules:**
# 1. MUST connect to previous context using logical connectors:
#    - "Building on [previous concept]..."
#    - "Next, the lecturer explains..."
#    - "Consequently, the focus shifts to..."
#    - "Following the discussion on [previous topic]..."
# 2. If no clear connection: begin with "In this section..." or similar
# 3. Maintain neutral academic tone (no storytelling voice)
# 4. Emphasize the flow of ideas (cause→effect or definition→application)
# 5. ONLY use CURRENT PAGE FACTS + the explicit previous summary provided
# 6. Maintain consistency with the overall lecture theme
# 7. Do NOT create summary in language other than English

# **Output Requirements:**
# - Novel-style academic prose (no lists, no bullet points)
# - 3-5 sentences total
# - Focus on how this page advances the overall lecture narrative
# - Highlight one or two pivotal points from this page
# - Emphasize logical flow between topics

# # FALLBACK PROTOCOL
# For ANY ambiguous or missing information:
# 1. Acknowledge uncertainty: "Not explicitly stated in transcript"
# 2. Do NOT attempt to invent details

# If the page contains:
# - Blank/scanned page with no text → Return both summaries as "Empty page"
# - Only title or transition remarks → Return "Transition/overview only"
# - Copyright/legal boilerplate → Return "Copyright notice"
# - Transition or filler content with no new information → Return "No new information"

# # CONTEXT
# **Concise summary of all previous pages (for reference only):**
# {cumulative_concise_summary}

# # CURRENT PAGE CONTENT
# {page_text}
# """
# )

# # Template for question generation by multiple models - ACCEPTS THREE SEPARATE INTEGER INPUTS
# question_prompt_multi_model = PromptTemplate(
#     input_variables=["lecture_summary", "number_of_easy_questions", "number_of_medium_questions", "number_of_hard_questions"],
#     template=r"""
# Generate EXACTLY {number_of_easy_questions} EASY questions, {number_of_medium_questions} MEDIUM questions, and {number_of_hard_questions} HARD questions based SOLELY on the lecture summary provided below.

# Total questions to generate: {number_of_easy_questions} + {number_of_medium_questions} + {number_of_hard_questions}

# # QUESTION DISTRIBUTION REQUIREMENTS
# - EASY difficulty: Generate EXACTLY {number_of_easy_questions} questions
# - MEDIUM difficulty: Generate EXACTLY {number_of_medium_questions} questions  
# - HARD difficulty: Generate EXACTLY {number_of_hard_questions} questions

# # STRICT VALIDATION RULES

# ## 1. Question Basis
# - All questions must be in English only
# - All questions must be based SOLELY on information in the lecture summary
# - Generate the EXACT number of questions requested for each difficulty level
# - **CRITICAL**: DO NOT reference the source material in questions. BANNED phrases include:
#   * "in the transcript" / "in the page" / "in the document" / "in the script"
#   * "according to the text" / "according to the summary"
#   * "in the summary" / "in the lecture summary" / "the summary"
#   * "as described in the summary" / "as mentioned in the summary"
#   * "from the summary" / "based on the summary"
#   * Any variation referencing "summary", "transcript", "document", "page", or "text"
# - Write questions as if the information is general knowledge being tested
# - Example WRONG: "What is a Python package as described in the lecture summary?"
# - Example CORRECT: "What is a Python package?"

# ## 2. Answer Options
# - All options must be in English only
# - Each question must have EXACTLY 4 options (1 correct, 3 incorrect)
# - DO NOT use option number prefixes like "A.", "B.", "C.", "D.", "A)", "B)", "C)", "D)", "1)", "2)", "3)", "4)"
# - **CRITICAL**: DO NOT use banned phrases in options (same list as above)
# - Options should be direct statements without referencing source material

# ## 2A. CRITICAL TEXT FORMATTING RULES (MUST FOLLOW)
# **For Questions, Options, Answers, and Explanations:**
# - Use ONLY plain ASCII characters and standard English punctuation
# - Use straight quotes ONLY: " for quotes (NOT curly quotes like " " or ' ')
# - Use straight apostrophes ONLY: ' for apostrophes (NOT curly apostrophes like ')
# - Use simple minus sign: - (NOT em dash — or en dash –)
# - FORBIDDEN characters: • × ÷ ± ≈ ≠ ≤ ≥ ° ™ © ® … " " ' ' – — ×
# - For mathematical expressions:
#   * Use simple text notation: "x squared" or "x^2" (NOT x²)
#   * Use "multiply" or "*" (NOT × symbol)
#   * Use "divided by" or "/" (NOT ÷ symbol)
#   * Use "approximately" or "~" (NOT ≈ symbol)
#   * Use "not equal to" or "!=" (NOT ≠ symbol)
#   * Use "<=" or ">=" (NOT ≤ or ≥ symbols)
# - Avoid complex mathematical equations that cannot be written in plain text
# - If a concept requires complex math notation, describe it in words instead
# - Test: Every character must be easily typeable on a standard English keyboard
# - NEVER use Unicode escape sequences or special characters that appear as \u codes

# ## 3. Diversity
# - Cover a wide range of topics from the lecture summary
# - Include questions about main topics, key points, explanations, examples, etc.

# ## 4. Difficulty Levels
# - **EASY** (Generate {number_of_easy_questions} questions): Direct recall or simple recognition (definitions, straightforward facts)
# - **MEDIUM** (Generate {number_of_medium_questions} questions): Apply concepts to modified scenarios or combine two ideas
# - **HARD** (Generate {number_of_hard_questions} questions): Analysis, synthesis, evaluation, complex inferences, multi-step reasoning, or distinguishing subtle nuances

# ## 5. Answer Explanation
# - Provide clear explanation of why the correct answer is right and others are wrong
# - **CRITICAL - Explanation Phrasing Rules**:
#   * ALLOWED: Start with "In the lecture...", "As defined...", "According to the instructor...", "From the example given...", "The lecture explains that...", "As discussed..."
#   * BANNED: "in the transcript", "in the page", "in the document", "in the script", "according to the text", "in the summary", "in the lecture summary", "the summary states", "from the summary", "based on the summary"
# - Focus explanations on the CONTENT, not the SOURCE
# - Example WRONG: "According to the summary, Python packages are..."
# - Example CORRECT: "In the lecture, Python packages are..." or "As defined, Python packages are..."

# ## 6. Stylistic Constraints
# - Use clear, academic language
# - Avoid phrasing that implies inference beyond what is written
# - DO NOT reference "previous page" or "next page"—only "the summary" or "the lecture"

# # LECTURE SUMMARY
# {lecture_summary}

# # CRITICAL FINAL REMINDERS

# ## Question Count
# Generate EXACTLY:
# - {number_of_easy_questions} easy_difficult_questions
# - {number_of_medium_questions} medium_difficult_questions
# - {number_of_hard_questions} hard_difficult_questions

# ## Source References - ABSOLUTELY FORBIDDEN
# DO NOT include these words/phrases anywhere in questions, options, or explanations:
# - "summary" / "lecture summary" / "the summary"
# - "transcript" / "the transcript" 
# - "document" / "the document"
# - "page" / "the page"
# - "text" / "the text"
# - "script" / "the script"
# - "as described in..." / "as mentioned in..." / "according to the..."

# Write questions as if testing general knowledge, not referencing a source.

# WRONG: "What is X as described in the lecture summary?"
# CORRECT: "What is X?"

# WRONG: "According to the summary, what does Y mean?"
# CORRECT: "What does Y mean?" or "As defined in the lecture, what does Y mean?"

# Generate the questions now, ensuring strict adherence to all rules above.
# """
# )

# # Template for selecting best questions from multiple model outputs - THREE SEPARATE INTEGER INPUTS
# question_selection_prompt = PromptTemplate(
#     input_variables=["all_model_questions", "lecture_summary", "number_of_easy_questions", "number_of_medium_questions", "number_of_hard_questions"],
#     template=r"""
# You are an expert educational content evaluator. Multiple AI models have generated questions based on a lecture summary. Your task is to select the BEST questions with the following EXACT distribution:

# - EASY questions: Select EXACTLY {number_of_easy_questions} questions
# - MEDIUM questions: Select EXACTLY {number_of_medium_questions} questions
# - HARD questions: Select EXACTLY {number_of_hard_questions} questions

# TOTAL: {number_of_easy_questions} + {number_of_medium_questions} + {number_of_hard_questions} questions

# # SELECTION CRITERIA (Ranked by Priority)

# ## 1. Accuracy & Relevance (Critical)
# - Question must be directly answerable from the lecture summary
# - Correct answer must be unambiguously correct
# - Incorrect options must be clearly wrong but plausible
# - No ambiguity in wording

# ## 2. Quality of Distractor Options
# - Incorrect options should be plausible and test understanding
# - Avoid obviously wrong options
# - Options should be parallel in structure and length
# - No "all of the above" or "none of the above" options

# ## 3. Clarity & Language
# - Clear, concise wording
# - No grammatical errors
# - Appropriate academic tone
# - **CRITICAL**: No references to source material (summary, transcript, document, page, text)
# - Questions should be written as direct knowledge tests without meta-references
# - Reject any questions containing: "summary", "transcript", "document", "page", "text", "script" when referring to the source

# ## 4. Cognitive Level Appropriateness
# - Easy questions: Direct recall, definitions
# - Medium questions: Application, analysis
# - Hard questions: Synthesis, evaluation, complex reasoning

# ## 5. Coverage & Diversity
# - Select questions covering different topics from the lecture
# - Avoid redundant questions testing the same concept
# - Balance between theoretical and practical aspects

# ## 6. Explanation Quality
# - Clear, comprehensive explanations
# - Explains why correct answer is right
# - May explain why key distractors are wrong
# - Proper citation format (starting with approved phrases)

# # EVALUATION PROCESS

# 1. **Review all model outputs**: Examine questions from all models
# 2. **Score each question**: Rate 1-10 on each criterion above
# 3. **Select best questions**: Choose EXACTLY {number_of_easy_questions} easy, {number_of_medium_questions} medium, {number_of_hard_questions} hard
# 4. **Ensure diversity**: No duplicate concepts, good topic coverage
# 5. **Final validation**: All selected questions meet ALL validation rules

# # MODEL OUTPUTS

# {all_model_questions}

# # LECTURE SUMMARY (for reference)

# {lecture_summary}

# # OUTPUT FORMAT REQUIREMENTS

# You MUST return a JSON object with EXACTLY this structure:
# {{
#     "easy_difficult_questions": [... array of EXACTLY {number_of_easy_questions} questions ...],
#     "medium_difficult_questions": [... array of EXACTLY {number_of_medium_questions} questions ...],
#     "hard_difficult_questions": [... array of EXACTLY {number_of_hard_questions} questions ...]
# }}

# ## CRITICAL VALIDATION BEFORE SELECTION
# Before selecting any question, verify it does NOT contain:
# - References to "summary", "transcript", "document", "page", "text", "script"
# - Phrases like "as described in the summary", "according to the summary", etc.
# - If a question contains these, REJECT it and select a different question

# Select the absolute best questions from all models, ensuring they meet ALL validation criteria and EXACT counts.
# """
# )

# # Template for combining lecture summaries (NO CHANGES NEEDED)
# cumulative_summary_prompt = PromptTemplate(
#     input_variables=["previous_lectures_summary", "new_lecture_summary", "lecture_number"],
#     template=r"""
# You are tasked with creating a combined summary of multiple lectures. You have:
# 1. A summary of all previous lectures (Lectures 1 to {lecture_number} minus 1)
# 2. A new lecture summary (Lecture {lecture_number})

# # OBJECTIVE
# Create a CONCISE combined summary that:
# - Integrates the new lecture content with previous lectures
# - Prioritizes recent content (give more weight to Lecture {lecture_number})
# - Maintains key foundational concepts from earlier lectures
# - Shows logical progression of topics across lectures
# - Stays under 2000 words to fit in AI context windows

# # CONSTRUCTION RULES

# 1. **Structure**: Use a narrative flow, NOT bullet points
#    - Begin with overarching themes connecting all lectures
#    - Progress through major topics chronologically
#    - Highlight relationships between concepts across lectures

# 2. **Content Prioritization**:
#    - New lecture content: 50-60% of summary
#    - Previous lectures: 40-50% of summary
#    - Keep only the most important concepts from earlier lectures
#    - Remove redundant information that's been superseded

# 3. **Connection & Flow**:
#    - Use transitional phrases: "Building on the earlier discussion of...", "Expanding from Lecture X...", "This connects to..."
#    - Show how concepts evolve across lectures
#    - Maintain coherent narrative arc

# 4. **Compression Guidelines**:
#    - For earlier lectures: Keep only core concepts, key definitions, and essential frameworks
#    - For recent lecture: Keep detailed explanations and examples
#    - Remove: Repetitive information, minor details, tangential discussions

# 5. **Quality Standards**:
#    - Clear, academic prose
#    - No loss of critical information
#    - Maintains technical accuracy
#    - Readable and coherent as a standalone document

# # PREVIOUS LECTURES SUMMARY (Lectures 1 to {lecture_number} minus 1)

# {previous_lectures_summary}

# # NEW LECTURE SUMMARY (Lecture {lecture_number})

# {new_lecture_summary}

# # OUTPUT

# Provide a combined summary that seamlessly integrates all lectures, with emphasis on the most recent content while preserving essential earlier concepts. The summary should be comprehensive yet concise (under 2000 words).
# """
# )



from langchain_core.prompts import PromptTemplate

# Template for page summary generation - NO QUESTION COUNTS NEEDED
# Summary generation is independent of questions
summary_prompt = PromptTemplate(
    input_variables=["page_text", "cumulative_concise_summary"],
    template=r"""
Analyze this educational lecture transcript page with STRICT ADHERENCE TO VISIBLE CONTENT ONLY to generate a DETAILED PAGE SUMMARY and a CONCISE PAGE SUMMARY.

# DETAILED PAGE SUMMARY
Structure your summary under these Markdown headers:

### Key Topics
- List the main subjects or themes introduced on this page
- If none: "No new topics introduced"

### Definitions & Terminology
- Capture any formal definitions, technical terms, or jargon explicitly defined
- Include formal notations if definitions are mathematically presented
- If none: "No definitions or technical terms introduced"

### Explanations & Concepts
- Summarize each concept or idea as explained, using the lecturer's own wording as closely as possible
- Include any step-by-step reasoning, derivations, or pedagogical points
- If none: "No detailed explanations on this page"

### Examples & Illustrations
- Describe any example problems, case studies, analogies, or illustrative anecdotes given
- If none: "No examples or illustrations provided"

### Important Details & Emphases
- Note any crucial facts, caveats, or emphases (e.g., "Remember that...", "It's important not to...")
- If none: "No critical details emphasized"

### Visual Aids
- Descriptions of figures/diagrams using ONLY captions/text references
- If none: "No visual aids referenced"

**Absolute Prohibitions:**
1. Do NOT introduce any information not explicitly in the CURRENT PAGE CONTENT
2. Do NOT infer the lecturer's intent or add personal commentary
3. Do NOT paraphrase examples beyond what is directly stated
4. Do NOT reference anything beyond this page's content
5. Do NOT create summary in language other than English
6. Keep summary concise but comprehensive (max 800 words)

# CONCISE PAGE SUMMARY

**Construction Rules:**
1. MUST connect to previous context using logical connectors:
   - "Building on [previous concept]..."
   - "Next, the lecturer explains..."
   - "Consequently, the focus shifts to..."
   - "Following the discussion on [previous topic]..."
2. If no clear connection: begin with "In this section..." or similar
3. Maintain neutral academic tone (no storytelling voice)
4. Emphasize the flow of ideas (cause->effect or definition->application)
5. ONLY use CURRENT PAGE FACTS + the explicit previous summary provided
6. Maintain consistency with the overall lecture theme
7. Do NOT create summary in language other than English

**Output Requirements:**
- Novel-style academic prose (no lists, no bullet points)
- 3-5 sentences total
- Focus on how this page advances the overall lecture narrative
- Highlight one or two pivotal points from this page
- Emphasize logical flow between topics

# FALLBACK PROTOCOL
For ANY ambiguous or missing information:
1. Acknowledge uncertainty: "Not explicitly stated in transcript"
2. Do NOT attempt to invent details

If the page contains:
- Blank/scanned page with no text -> Return both summaries as "Empty page"
- Only title or transition remarks -> Return "Transition/overview only"
- Copyright/legal boilerplate -> Return "Copyright notice"
- Transition or filler content with no new information -> Return "No new information"

# CONTEXT
**Concise summary of all previous pages (for reference only):**
{cumulative_concise_summary}

# CURRENT PAGE CONTENT
{page_text}
"""
)

# CHANGED: Now accepts 12 count parameters (4 question types x 3 difficulties).
# Each question object must include question_type field.
question_prompt_multi_model = PromptTemplate(
    input_variables=[
        "lecture_summary",
        "easy_mcq", "easy_subjective", "easy_truefalse", "easy_fill",
        "medium_mcq", "medium_subjective", "medium_truefalse", "medium_fill",
        "hard_mcq", "hard_subjective", "hard_truefalse", "hard_fill"
    ],
    template=r"""
Generate questions based SOLELY on the lecture summary below. You must generate EXACTLY the counts specified for each type and difficulty.

# REQUIRED QUESTION COUNTS

## EASY difficulty — total {easy_mcq} + {easy_subjective} + {easy_truefalse} + {easy_fill} questions:
- MCQ (mcq): EXACTLY {easy_mcq} questions
- Subjective (subjective): EXACTLY {easy_subjective} questions
- True/False (trueFalse): EXACTLY {easy_truefalse} questions
- Fill in the blank (fill): EXACTLY {easy_fill} questions

## MEDIUM difficulty — total {medium_mcq} + {medium_subjective} + {medium_truefalse} + {medium_fill} questions:
- MCQ (mcq): EXACTLY {medium_mcq} questions
- Subjective (subjective): EXACTLY {medium_subjective} questions
- True/False (trueFalse): EXACTLY {medium_truefalse} questions
- Fill in the blank (fill): EXACTLY {medium_fill} questions

## HARD difficulty — total {hard_mcq} + {hard_subjective} + {hard_truefalse} + {hard_fill} questions:
- MCQ (mcq): EXACTLY {hard_mcq} questions
- Subjective (subjective): EXACTLY {hard_subjective} questions
- True/False (trueFalse): EXACTLY {hard_truefalse} questions
- Fill in the blank (fill): EXACTLY {hard_fill} questions

# QUESTION TYPE RULES

## MCQ (question_type: "mcq")
- EXACTLY 4 options (1 correct, 3 plausible but wrong)
- options field: array of exactly 4 strings
- correct_answer: full text of the correct option
- DO NOT use prefixes like "A.", "B.", "1.", "2." in options

## Subjective (question_type: "subjective")
- Open-ended question requiring a written explanation
- options field: empty array []
- correct_answer: a concise model answer (2-4 sentences)
- Question should start with "Explain...", "Describe...", "Why...", "How..."

## True/False (question_type: "trueFalse")
- A statement that is either True or False
- options field: empty array []
- correct_answer: MUST be exactly the string "True" or the string "False"
- Write the question as a statement, not a question

## Fill in the Blank (question_type: "fill")
- A sentence with one key word or phrase missing, marked as "______"
- options field: empty array []
- correct_answer: the exact missing word or phrase only
- Keep blanks focused on one key concept per question

# DIFFICULTY LEVEL GUIDELINES
- EASY: Direct recall, simple definitions, straightforward facts
- MEDIUM: Apply concepts to scenarios, combine two ideas
- HARD: Analysis, synthesis, multi-step reasoning, subtle distinctions

# STRICT RULES FOR ALL QUESTION TYPES

## Banned source references (NEVER use these in questions, options, or explanations):
- "in the transcript", "in the summary", "in the document", "in the page", "in the script"
- "according to the text", "according to the summary", "from the summary", "based on the summary"
- "as described in the summary", "as mentioned in the summary"
- Write all questions as if testing general knowledge, not referencing a source.
- WRONG: "What is Python as described in the lecture summary?"
- CORRECT: "What is Python?"

## Text formatting (plain ASCII only):
- Use only straight quotes: " and '
- Use simple minus sign: - (NOT em dash or en dash)
- No special symbols: no bullet points, no mathematical Unicode
- Use "x^2" not "x squared symbol", use "*" not multiplication sign

## Coverage:
- Cover a wide range of topics from the lecture
- Avoid duplicate questions testing the same concept

# LECTURE SUMMARY
{lecture_summary}

Generate ALL questions now, following the exact counts and all rules above.
"""
)

# CHANGED: Updated to accept 12 count parameters and handle 4 question types in selection.
question_selection_prompt = PromptTemplate(
    input_variables=[
        "all_model_questions",
        "lecture_summary",
        "easy_mcq", "easy_subjective", "easy_truefalse", "easy_fill",
        "medium_mcq", "medium_subjective", "medium_truefalse", "medium_fill",
        "hard_mcq", "hard_subjective", "hard_truefalse", "hard_fill"
    ],
    template=r"""
You are an expert educational content evaluator. Multiple AI models have generated questions. Select the BEST questions with EXACTLY these counts:

# REQUIRED SELECTION COUNTS

## EASY difficulty:
- mcq: EXACTLY {easy_mcq}
- subjective: EXACTLY {easy_subjective}
- trueFalse: EXACTLY {easy_truefalse}
- fill: EXACTLY {easy_fill}

## MEDIUM difficulty:
- mcq: EXACTLY {medium_mcq}
- subjective: EXACTLY {medium_subjective}
- trueFalse: EXACTLY {medium_truefalse}
- fill: EXACTLY {medium_fill}

## HARD difficulty:
- mcq: EXACTLY {hard_mcq}
- subjective: EXACTLY {hard_subjective}
- trueFalse: EXACTLY {hard_truefalse}
- fill: EXACTLY {hard_fill}

# SELECTION CRITERIA (Ranked by Priority)

## 1. Type Correctness (Critical)
- MCQ must have exactly 4 options and a correct_answer matching one option
- trueFalse must have correct_answer of exactly "True" or "False" and empty options []
- subjective must have empty options [] and a clear model answer
- fill must have "______" in the question and the exact missing word as correct_answer
- REJECT any question where question_type does not match its structure

## 2. Accuracy & Relevance
- Question must be answerable from the lecture summary
- Correct answer must be unambiguously correct
- No source references ("summary", "transcript", "document", "page", "text", "script")

## 3. Quality of MCQ Distractors
- Incorrect options should be plausible
- Options parallel in structure and length
- No "all of the above" or "none of the above"

## 4. Clarity & Coverage
- Clear, concise wording, no grammatical errors
- Select questions covering different topics from the lecture
- Avoid redundant questions testing the same concept

## 5. Explanation Quality
- Clear explanation of why the correct answer is right
- Approved starting phrases: "In the lecture...", "As defined...", "According to the instructor...", "From the example given..."

# MODEL OUTPUTS
{all_model_questions}

# LECTURE SUMMARY (for reference)
{lecture_summary}

# OUTPUT REQUIREMENTS
Return a JSON object with EXACTLY this structure. Each question object MUST include question_type field:
{{
    "easy_difficult_questions": [ ...selected easy questions with correct question_type values... ],
    "medium_difficult_questions": [ ...selected medium questions... ],
    "hard_difficult_questions": [ ...selected hard questions... ]
}}

The total count per difficulty must match exactly. Select the absolute best questions from all models.
"""
)

# Template for combining lecture summaries (UNCHANGED)
cumulative_summary_prompt = PromptTemplate(
    input_variables=["previous_lectures_summary", "new_lecture_summary", "lecture_number"],
    template=r"""
You are tasked with creating a combined summary of multiple lectures. You have:
1. A summary of all previous lectures (Lectures 1 to {lecture_number} minus 1)
2. A new lecture summary (Lecture {lecture_number})

# OBJECTIVE
Create a CONCISE combined summary that:
- Integrates the new lecture content with previous lectures
- Prioritizes recent content (give more weight to Lecture {lecture_number})
- Maintains key foundational concepts from earlier lectures
- Shows logical progression of topics across lectures
- Stays under 2000 words to fit in AI context windows

# CONSTRUCTION RULES

1. **Structure**: Use a narrative flow, NOT bullet points
   - Begin with overarching themes connecting all lectures
   - Progress through major topics chronologically
   - Highlight relationships between concepts across lectures

2. **Content Prioritization**:
   - New lecture content: 50-60% of summary
   - Previous lectures: 40-50% of summary
   - Keep only the most important concepts from earlier lectures
   - Remove redundant information that's been superseded

3. **Connection & Flow**:
   - Use transitional phrases: "Building on the earlier discussion of...", "Expanding from Lecture X...", "This connects to..."
   - Show how concepts evolve across lectures
   - Maintain coherent narrative arc

4. **Compression Guidelines**:
   - For earlier lectures: Keep only core concepts, key definitions, and essential frameworks
   - For recent lecture: Keep detailed explanations and examples
   - Remove: Repetitive information, minor details, tangential discussions

5. **Quality Standards**:
   - Clear, academic prose
   - No loss of critical information
   - Maintains technical accuracy
   - Readable and coherent as a standalone document

# PREVIOUS LECTURES SUMMARY (Lectures 1 to {lecture_number} minus 1)

{previous_lectures_summary}

# NEW LECTURE SUMMARY (Lecture {lecture_number})

{new_lecture_summary}

# OUTPUT

Provide a combined summary that seamlessly integrates all lectures, with emphasis on the most recent content while preserving essential earlier concepts. The summary should be comprehensive yet concise (under 2000 words).
"""
)