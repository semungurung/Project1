from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('upload/', views.upload_document, name='upload_document'),
    path('vessel-selection/', views.vessel_selection, name='vessel_selection'),
    path('questionnaire/<int:vessel_id>/', views.questionnaire, name='questionnaire'),
    path('results/<int:vessel_id>/', views.results, name='results'),
    path('answer-question/<int:question_id>/', views.answer_question, name='answer_question'),
    path('process-custom-question/<int:vessel_id>/', views.process_custom_question, name='process_custom_question'),
]
