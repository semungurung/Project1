from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import pre_delete
from django.dispatch import receiver
import os

def document_upload_path(instance, filename):
    """
    Define upload path for documents based on document type
    """
    return f'documents/{instance.document_type}/{filename}'

class Document(models.Model):
    """
    Model for storing uploaded PDF documents
    """
    DOCUMENT_TYPES = [
        ('legislation', 'Legislation'),
        ('regulation', 'Regulation'),
        ('marine_order', 'Marine Order'),
    ]
    
    title = models.CharField(max_length=255)
    file = models.FileField(upload_to=document_upload_path)
    document_type = models.CharField(max_length=50, choices=DOCUMENT_TYPES, default='legislation')
    upload_date = models.DateTimeField(auto_now_add=True)
    uploader = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    processed = models.BooleanField(default=False)
    
    def __str__(self):
        return self.title
    
    def filename(self):
        return os.path.basename(self.file.name)
    
    def delete(self, *args, **kwargs):
        if self.file:
            if os.path.isfile(self.file.path):
                try:
                    os.remove(self.file.path)
                except (PermissionError, OSError) as e:
                    print(f"Error deleting file {self.file.path}: {e}")
        super().delete(*args, **kwargs)

class ProcessedContent(models.Model):
    """
    Model for storing processed content from documents
    """
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='processed_contents')
    content = models.TextField()
    processed_date = models.DateTimeField(auto_now_add=True)
    document_type = models.CharField(max_length=50, choices=[
        ('legislation', 'Legislation'),
        ('regulation', 'Regulation'),
        ('marine_order', 'Marine Order'),
    ])
    
    def __str__(self):
        return f"{self.document.title} - {self.document_type}"

class VesselCategory(models.Model):
    """
    Model for vessel categories
    """
    name = models.CharField(max_length=100)
    description = models.TextField()
    
    def __str__(self):
        return self.name
    
    class Meta:
        verbose_name_plural = "Vessel Categories"

class Questionnaire(models.Model):
    """
    Model for questionnaires associated with vessel categories
    """
    vessel_category = models.ForeignKey(VesselCategory, on_delete=models.CASCADE, related_name='questionnaires')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    
    def __str__(self):
        return self.title

class Section(models.Model):
    """
    Model for questionnaire sections
    """
    questionnaire = models.ForeignKey(Questionnaire, on_delete=models.CASCADE, related_name='sections')
    name = models.CharField(max_length=100)
    order = models.IntegerField(default=0)
    
    def __str__(self):
        return self.name
    
    class Meta:
        ordering = ['order']
        unique_together = ['questionnaire', 'name']

class Question(models.Model):
    """
    Model for questions in questionnaires
    """
    questionnaire = models.ForeignKey(Questionnaire, on_delete=models.CASCADE, related_name='questions')
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='questions')
    text = models.TextField()
    order = models.IntegerField(default=0)
    
    def __str__(self):
        return self.text[:50]
    
    class Meta:
        ordering = ['section__order', 'order']

class UserResponse(models.Model):
    """
    Model for user responses to questionnaires
    """
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    vessel_category = models.ForeignKey(VesselCategory, on_delete=models.CASCADE)
    submission_date = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        user_str = self.user.username if self.user else "Anonymous"
        return f"{user_str} - {self.vessel_category.name} - {self.submission_date}"

class QuestionResponse(models.Model):
    """
    Model for responses to individual questions
    """
    user_response = models.ForeignKey(UserResponse, on_delete=models.CASCADE, related_name='question_responses')
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    ai_response = models.TextField()
    legislation_content = models.TextField(blank=True, null=True)
    regulation_content = models.TextField(blank=True, null=True)
    marine_order_content = models.TextField(blank=True, null=True)
    
    def __str__(self):
        return f"Response to: {self.question.text[:30]}"

# Signal handler to ensure files are deleted even with bulk delete operations
@receiver(pre_delete, sender=Document)
def delete_document_file(sender, instance, **kwargs):
    """Delete the file from filesystem when Document object is deleted."""
    if instance.file:
        if os.path.isfile(instance.file.path):
            try:
                os.remove(instance.file.path)
            except (PermissionError, OSError) as e:
                print(f"Error deleting file {instance.file.path}: {e}")
