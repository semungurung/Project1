# Generated manually

from django.db import migrations, models
import django.db.models.deletion

def link_questions_to_sections(apps, schema_editor):
    """
    Link existing Question objects to their corresponding Section objects
    """
    Question = apps.get_model('core', 'Question')
    Section = apps.get_model('core', 'Section')
    
    # For each question, find the corresponding section and link it
    for question in Question.objects.all():
        questionnaire = question.questionnaire
        section_name = question.section if question.section else "General Questions"
        
        try:
            # Find the section with the matching name for this questionnaire
            section = Section.objects.get(
                questionnaire=questionnaire,
                name=section_name
            )
            
            # Link the question to the section
            question.section_new = section
            question.save()
        except Section.DoesNotExist:
            # If the section doesn't exist, create it
            section = Section.objects.create(
                questionnaire=questionnaire,
                name=section_name,
                order=0
            )
            
            # Link the question to the section
            question.section_new = section
            question.save()

def reverse_migration(apps, schema_editor):
    """
    Copy section names back to the section field
    """
    Question = apps.get_model('core', 'Question')
    
    for question in Question.objects.all():
        if question.section_new:
            question.section = question.section_new.name
            question.save()

class Migration(migrations.Migration):

    dependencies = [
        ('core', '0005_convert_sections'),
    ]

    operations = [
        # Add a new field for the ForeignKey
        migrations.AddField(
            model_name='question',
            name='section_new',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name='questions', to='core.section'),
        ),
        
        # Run the data migration
        migrations.RunPython(link_questions_to_sections, reverse_migration),
        
        # Remove the old section field
        migrations.RemoveField(
            model_name='question',
            name='section',
        ),
        
        # Rename the new field to 'section'
        migrations.RenameField(
            model_name='question',
            old_name='section_new',
            new_name='section',
        ),
        
        # Make the section field required
        migrations.AlterField(
            model_name='question',
            name='section',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='questions', to='core.section'),
        ),
    ]
