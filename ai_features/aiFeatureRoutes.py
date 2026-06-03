from fastapi import APIRouter
from documentation.aiFetureDocumentation import LactureQuestionAnswerGenerationModel
from ai_features.views.QuestionAnswerGenerationModel import GenerateSummariesAPI, GenerateQuestionsAPI

aiFeatureRoutes = APIRouter(prefix="/Ai_Features", tags=["AI"])

aiFeatureRoutes.add_api_route("/GenerateSummariesAPI", GenerateSummariesAPI, methods=["POST"], description=LactureQuestionAnswerGenerationModel)
aiFeatureRoutes.add_api_route("/GenerateQuestionsAPI", GenerateQuestionsAPI, methods=["POST"], description=LactureQuestionAnswerGenerationModel)
