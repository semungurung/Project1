from django.contrib import admin
from .models import (
    Document, 
    ProcessedContent, 
    VesselCategory, 
    Questionnaire, 
    Section,
    Question, 
    UserResponse, 
    QuestionResponse
)

class ProcessedContentInline(admin.TabularInline):
    model = ProcessedContent
    extra = 0

@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'document_type', 'upload_date', 'uploader', 'processed')
    list_filter = ('processed', 'upload_date')
    search_fields = ('title',)
    inlines = [ProcessedContentInline]

@admin.register(ProcessedContent)
class ProcessedContentAdmin(admin.ModelAdmin):
    list_display = ('document', 'document_type', 'processed_date')
    list_filter = ('document_type', 'processed_date')
    search_fields = ('document__title',)

class QuestionInline(admin.TabularInline):
    model = Question
    extra = 0
    fields = ('text', 'order')

class SectionInline(admin.TabularInline):
    model = Section
    extra = 0
    fields = ('name', 'order')

@admin.register(VesselCategory)
class VesselCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')
    search_fields = ('name',)

@admin.register(Questionnaire)
class QuestionnaireAdmin(admin.ModelAdmin):
    list_display = ('title', 'vessel_category')
    list_filter = ('vessel_category',)
    search_fields = ('title',)
    inlines = [SectionInline]

@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ('name', 'questionnaire', 'order', 'question_count')
    list_filter = ('questionnaire',)
    search_fields = ('name', 'questionnaire__title')
    ordering = ('questionnaire', 'order')
    # inlines = [QuestionInline]
    
    def question_count(self, obj):
        return obj.questions.count()
    question_count.short_description = 'Questions'

@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('text', 'questionnaire', 'section', 'order')
    list_filter = ('questionnaire', 'section')
    search_fields = ('text',)
    ordering = ('section__questionnaire', 'section', 'order')
    
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        """
        Override formfield_for_foreignkey to filter sections by questionnaire
        """
        if db_field.name == 'section' and request.GET.get('questionnaire'):
            kwargs['queryset'] = Section.objects.filter(
                questionnaire_id=request.GET.get('questionnaire')
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

class QuestionResponseInline(admin.TabularInline):
    model = QuestionResponse
    extra = 0
    readonly_fields = ('question', 'ai_response', 'legislation_content', 'regulation_content', 'marine_order_content')

@admin.register(UserResponse)
class UserResponseAdmin(admin.ModelAdmin):
    list_display = ('user', 'vessel_category', 'submission_date')
    list_filter = ('vessel_category', 'submission_date')
    search_fields = ('user__username',)
    inlines = [QuestionResponseInline]

@admin.register(QuestionResponse)
class QuestionResponseAdmin(admin.ModelAdmin):
    list_display = ('user_response', 'question')
    list_filter = ('user_response__vessel_category',)
    search_fields = ('question__text', 'ai_response')
    readonly_fields = ('ai_response', 'legislation_content', 'regulation_content', 'marine_order_content')
