# Generated manually

from django.db import migrations

def create_sections_from_questions(apps, schema_editor):
    """
    Create Section objects from existing Question section strings
    """
    Questionnaire = apps.get_model('core', 'Questionnaire')
    Question = apps.get_model('core', 'Question')
    Section = apps.get_model('core', 'Section')
    
    # For each questionnaire, find all unique section names and create Section objects
    for questionnaire in Questionnaire.objects.all():
        # Get all unique section names for this questionnaire
        section_names = Question.objects.filter(
            questionnaire=questionnaire
        ).values_list('section', flat=True).distinct()
        
        # Create a Section object for each unique section name
        for i, name in enumerate(section_names):
            # Use "General Questions" for empty or None section names
            section_name = name if name else "General Questions"
            
            # Create the Section object
            Section.objects.get_or_create(
                questionnaire=questionnaire,
                name=section_name,
                defaults={'order': i}
            )

def reverse_migration(apps, schema_editor):
    """
    Delete all Section objects
    """
    Section = apps.get_model('core', 'Section')
    Section.objects.all().delete()

class Migration(migrations.Migration):

    dependencies = [
        ('core', '0004_add_section_model'),
    ]

    operations = [
        migrations.RunPython(create_sections_from_questions, reverse_migration),
    ]
