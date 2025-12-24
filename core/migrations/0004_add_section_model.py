# Generated manually

from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):

    dependencies = [
        ('core', '0003_remove_question_created_by_remove_question_is_custom'),
    ]

    operations = [
        migrations.CreateModel(
            name='Section',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100)),
                ('order', models.IntegerField(default=0)),
                ('questionnaire', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='sections', to='core.questionnaire')),
            ],
            options={
                'ordering': ['order'],
                'unique_together': {('questionnaire', 'name')},
            },
        ),
        # We'll add the section field to Question in a separate migration
    ]
