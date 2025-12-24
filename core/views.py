from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.conf import settings
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from django.db.models import Count
import os
import json
import concurrent.futures

from .models import Document, VesselCategory, Questionnaire, Section, Question, UserResponse, QuestionResponse
from .pdf_processor import PDFProcessor
from .openai_client import OpenAIClient
from .document_cache import DocumentCache

@login_required
def dashboard(request):
    """
    Dashboard view for authenticated users
    """
    user = request.user
    selected_vessel_id = request.GET.get('vessel_id')
    
    # Get vessel categories the user has completed questionnaires for
    vessel_categories = VesselCategory.objects.filter(
        userresponse__user=user
    ).distinct().annotate(
        responses_count=Count('userresponse')
    )
    
    # Get user responses (questionnaires completed)
    user_responses = UserResponse.objects.filter(user=user).order_by('-submission_date')
    recent_responses = user_responses[:5]  # Get 5 most recent
    
    # Get documents uploaded by the user
    documents = Document.objects.filter(uploader=user).order_by('-upload_date')
    recent_documents = documents[:5]  # Get 5 most recent
    
    # Get key requirements (question responses)
    if selected_vessel_id:
        selected_vessel = get_object_or_404(VesselCategory, id=selected_vessel_id)
        key_requirements = QuestionResponse.objects.filter(
            user_response__user=user,
            user_response__vessel_category=selected_vessel
        ).select_related('question', 'user_response__vessel_category')[:10]
    else:
        selected_vessel = None
        key_requirements = QuestionResponse.objects.filter(
            user_response__user=user
        ).select_related('question', 'user_response__vessel_category')[:10]
    
    # Calculate statistics
    vessel_categories_count = vessel_categories.count()
    user_responses_count = user_responses.count()
    total_requirements = QuestionResponse.objects.filter(user_response__user=user).count()
    documents_count = documents.count()
    
    context = {
        'vessel_categories': vessel_categories,
        'recent_responses': recent_responses,
        'recent_documents': recent_documents,
        'key_requirements': key_requirements,
        'selected_vessel': selected_vessel,
        'vessel_categories_count': vessel_categories_count,
        'user_responses_count': user_responses_count,
        'total_requirements': total_requirements,
        'documents_count': documents_count,
    }
    
    return render(request, 'core/dashboard.html', context)

def home(request):
    """
    Home page view
    """
    # If user is authenticated, redirect to dashboard
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'core/home.html')

@login_required
def upload_document(request):
    """
    Handle document upload (admin only)
    """
    # Check if user is admin, if not redirect to dashboard with message
    if not request.user.is_staff and not request.user.is_superuser:
        messages.error(request, 'Only administrators can upload documents.')
        return redirect('dashboard')
    
    if request.method == 'POST':
        upload_mode = request.POST.get('upload_mode', 'single')
        
        if upload_mode == 'single':
            # Single document upload
            title = request.POST.get('title')
            document_file = request.FILES.get('document')
            document_type = request.POST.get('document_type', 'legislation')
            
            if not document_file:
                messages.error(request, 'Please select a document to upload.')
                return render(request, 'core/upload_document.html')
                
            if not title:
                messages.error(request, 'Please enter a title for the document.')
                return render(request, 'core/upload_document.html')
            
            if not document_file.name.lower().endswith('.pdf'):
                messages.error(request, 'Only PDF files are allowed.')
                return render(request, 'core/upload_document.html')
            
            # Create and process the document
            document = Document.objects.create(
                title=title,
                file=document_file,
                document_type=document_type,
                uploader=request.user
            )
            
            try:
                success = PDFProcessor.process_document(document)
                if success:
                    # Invalidate the cache when a new document is added
                    DocumentCache.invalidate_cache()
                    messages.success(request, f'Document "{title}" uploaded and processed successfully!')
                else:
                    messages.warning(request, f'Document "{title}" uploaded but processing failed. Please try again.')
            except Exception as e:
                messages.error(request, f'Error processing document: {str(e)}')
        
        else:
            # Bulk document upload
            document_files = request.FILES.getlist('documents')
            document_type = request.POST.get('bulk_document_type', 'legislation')
            use_filename_as_title = request.POST.get('use_filename_as_title') == 'on'
            
            if not document_files:
                messages.error(request, 'Please select at least one document to upload.')
                return render(request, 'core/upload_document.html')
            
            # Process each document
            success_count = 0
            fail_count = 0
            
            for document_file in document_files:
                if not document_file.name.lower().endswith('.pdf'):
                    messages.warning(request, f'Skipping non-PDF file: {document_file.name}')
                    continue
                
                # Generate title from filename if requested
                if use_filename_as_title:
                    title = os.path.splitext(document_file.name)[0]
                else:
                    # Use a generic title with timestamp
                    from datetime import datetime
                    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
                    title = f"{document_type.capitalize()} Document {timestamp}"
                
                # Create and process the document
                document = Document.objects.create(
                    title=title,
                    file=document_file,
                    document_type=document_type,
                    uploader=request.user
                )
                
                try:
                    success = PDFProcessor.process_document(document)
                    if success:
                        success_count += 1
                    else:
                        fail_count += 1
                        document.delete()  # Clean up if processing failed
                except Exception as e:
                    print(f"Error processing document {document.id}: {str(e)}")
                    fail_count += 1
                    document.delete()  # Clean up if processing failed
            
            if success_count > 0:
                # Invalidate the cache when new documents are added
                DocumentCache.invalidate_cache()
                messages.success(request, f'Successfully uploaded and processed {success_count} document(s).')
            if fail_count > 0:
                messages.warning(request, f'Failed to process {fail_count} document(s).')
        
        return redirect('upload_document')
    
    documents = Document.objects.all().order_by('-upload_date')
    return render(request, 'core/upload_document.html', {'documents': documents})

def vessel_selection(request):
    """
    Display vessel category selection
    """
    vessel_categories = VesselCategory.objects.all()
    return render(request, 'core/vessel_selection.html', {'vessel_categories': vessel_categories})

def questionnaire(request, vessel_id):
    """
    Display and process questionnaire for selected vessel category
    """
    vessel_category = get_object_or_404(VesselCategory, id=vessel_id)
    
    if not Document.objects.filter(processed=True).exists():
        messages.warning(request, 'No processed documents available. Please upload and process documents first.')
        return redirect('upload_document')
    
    questionnaire = get_object_or_404(Questionnaire, vessel_category=vessel_category)
    
    # Get all sections for this questionnaire, ordered by their order field
    sections = Section.objects.filter(questionnaire=questionnaire).order_by('order')
    
    # If no sections exist, create a default "General Questions" section
    if not sections.exists():
        sections = [Section.objects.create(
            questionnaire=questionnaire,
            name="General Questions",
            order=0
        )]
    
    # Get all questions for this questionnaire, ordered by section and then by order within section
    questions = Question.objects.filter(
        questionnaire=questionnaire
    ).order_by('section__order', 'order')
    
    if request.method == 'POST':
        user = request.user if request.user.is_authenticated else None
        user_response = UserResponse.objects.create(
            user=user,
            vessel_category=vessel_category
        )
        
        try:
            openai_client = OpenAIClient(api_key=os.environ.get('OPENAI_API_KEY'))
            
            # Collect questions to process
            questions_to_process = []
            for question in questions:
                question_id = str(question.id)
                if question_id in request.POST:
                    questions_to_process.append(question)
            
            # Define a function to process a single question
            def process_question(question):
                context = PDFProcessor.get_context_for_question(
                    question.text, 
                    vessel_category.name
                )
                
                # Print debug info about the context
                print(f"\n\n========== VIEWS.PY DEBUG INFO ==========")
                print(f"Question: {question.text}")
                print(f"Context length: {len(context)} characters")
                print(f"First 500 characters of context: {context[:500]}...")
                print(f"Last 500 characters of context: ...{context[-500:]}")
                print(f"===========================================\n\n")
                
                response = openai_client.process_questionnaire(
                    question.text,
                    context,
                    vessel_category.name
                )
                
                question_response = QuestionResponse.objects.create(
                    user_response=user_response,
                    question=question,
                    ai_response=response['ai_response'],
                    legislation_content=response['legislation_content'],
                    regulation_content=response['regulation_content'],
                    marine_order_content=response['marine_order_content']
                )
                
                return question_response
            
            # Process questions in parallel
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                # Submit all questions for processing
                future_to_question = {executor.submit(process_question, q): q for q in questions_to_process}
                
                # Collect results as they complete
                for future in concurrent.futures.as_completed(future_to_question):
                    try:
                        future.result()
                    except Exception as exc:
                        question = future_to_question[future]
                        print(f'Question "{question.text}" generated an exception: {exc}')
            
            messages.success(request, 'Questionnaire processed successfully!')
            return redirect('results', vessel_id=vessel_category.id)
        
        except Exception as e:
            messages.error(request, f'Error processing questionnaire: {str(e)}')
            user_response.delete()
    
    return render(request, 'core/questionnaire.html', {
        'vessel_category': vessel_category,
        'questionnaire': questionnaire,
        'questions': questions
    })

def results(request, vessel_id):
    """
    Process and display results for a questionnaire section
    """
    try:
        vessel_category = get_object_or_404(VesselCategory, id=vessel_id)
        
        if request.method != 'POST':
            return redirect('questionnaire', vessel_id=vessel_id)
        
        section_name = request.POST.get('section', 'General')
        question_ids = request.POST.getlist('question_ids')
        
        if not question_ids:
            messages.error(request, 'No questions selected.')
            return redirect('questionnaire', vessel_id=vessel_id)
        
        user = request.user if request.user.is_authenticated else None
        
        # Create a new UserResponse for each submission to ensure all questions are processed
        user_response = UserResponse.objects.create(
            user=user,
            vessel_category=vessel_category
        )
        
        if not Document.objects.filter(processed=True).exists():
            messages.warning(request, 'No processed documents available. Please upload and process documents first.')
            return redirect('upload_document')
        
        question_responses = []
        
        # Initialize OpenAI client
        openai_client = OpenAIClient(api_key=os.environ.get('OPENAI_API_KEY'))
        
        # Define a function to process a single question
        def process_question(question_id):
            question = get_object_or_404(Question, id=question_id)
            
            context = PDFProcessor.get_context_for_question(
                question.text, 
                vessel_category.name
            )
            
            response = openai_client.process_questionnaire(
                question.text,
                context,
                vessel_category.name
            )
            
            # Create a new QuestionResponse for each question
            question_response = QuestionResponse.objects.create(
                user_response=user_response,
                question=question,
                ai_response=response['ai_response'],
                legislation_content=response['legislation_content'],
                regulation_content=response['regulation_content'],
                marine_order_content=response['marine_order_content']
            )
            
            return question_response
        
        # Process questions in parallel using ThreadPoolExecutor
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            # Submit all questions for processing
            future_to_question = {executor.submit(process_question, qid): qid for qid in question_ids}
            
            # Collect results as they complete
            for future in concurrent.futures.as_completed(future_to_question):
                try:
                    question_response = future.result()
                    question_responses.append(question_response)
                except Exception as exc:
                    question_id = future_to_question[future]
                    print(f'Question {question_id} generated an exception: {exc}')
        
        # Ensure all question responses are included in the results
        all_responses = QuestionResponse.objects.filter(
            user_response=user_response
        ).select_related('question')
        
        grouped_responses = {section_name: all_responses}
        
        return render(request, 'core/results.html', {
            'user_response': user_response,
            'grouped_responses': grouped_responses,
            'vessel_category': vessel_category,
            'section_name': section_name,
            'question_responses': question_responses
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        messages.error(request, f'Error processing questions: {str(e)}')
        return redirect('questionnaire', vessel_id=vessel_id)

@require_POST
def answer_question(request, question_id):
    """
    Process a single question and return the AI-generated answer
    """
    try:
        question = get_object_or_404(Question, id=question_id)
        vessel_category = question.questionnaire.vessel_category
        
        if not Document.objects.filter(processed=True).exists():
            return JsonResponse({
                'error': 'No processed documents available. Please upload and process documents first.'
            }, status=400)
        
        user = request.user if request.user.is_authenticated else None
        
        # Create a new UserResponse for this individual question
        user_response = UserResponse.objects.create(
            user=user,
            vessel_category=vessel_category
        )
        
        # Process the question directly without using ThreadPoolExecutor
        # This simplifies the error handling and makes it easier to debug
        try:
            # Get context for the question
            context = PDFProcessor.get_context_for_question(
                question.text, 
                vessel_category.name
            )
            
            # Initialize OpenAI client
            openai_client = OpenAIClient(api_key=os.environ.get('OPENAI_API_KEY'))
            
            # Process the question
            response = openai_client.process_questionnaire(
                question.text,
                context,
                vessel_category.name
            )
            
            # Create a new QuestionResponse
            QuestionResponse.objects.create(
                user_response=user_response,
                question=question,
                ai_response=response['ai_response'],
                legislation_content=response['legislation_content'],
                regulation_content=response['regulation_content'],
                marine_order_content=response['marine_order_content']
            )
            
            # Return the AI response
            return JsonResponse({
                'ai_response': response['ai_response']
            })
            
        except Exception as e:
            # Log the detailed error
            import traceback
            traceback.print_exc()
            
            # Return a more detailed error message
            error_message = f"Error processing question: {str(e)}"
            print(error_message)
            
            return JsonResponse({
                'error': error_message
            }, status=500)
        
    except Exception as e:
        # Log the detailed error
        import traceback
        traceback.print_exc()
        
        return JsonResponse({
            'error': f'Error processing question: {str(e)}'
        }, status=500)

@require_POST
def process_custom_question(request, vessel_id):
    """
    Process a custom question submitted by the user
    """
    try:
        # Parse JSON data from request body
        try:
            data = json.loads(request.body)
            custom_question = data.get('custom_question', '').strip()
        except json.JSONDecodeError:
            return JsonResponse({
                'error': 'Invalid JSON data'
            }, status=400)
        
        if not custom_question:
            return JsonResponse({
                'error': 'No question provided'
            }, status=400)
        
        vessel_category = get_object_or_404(VesselCategory, id=vessel_id)
        
        if not Document.objects.filter(processed=True).exists():
            return JsonResponse({
                'error': 'No processed documents available. Please upload and process documents first.'
            }, status=400)
        
        # Create a new UserResponse for this custom question
        user = request.user if request.user.is_authenticated else None
        user_response = UserResponse.objects.create(
            user=user,
            vessel_category=vessel_category
        )
        
        # Process the question directly without using ThreadPoolExecutor
        try:
            # Get context for the custom question
            context = PDFProcessor.get_context_for_question(
                custom_question, 
                vessel_category.name
            )
            
            # Process the question using OpenAI
            openai_client = OpenAIClient(api_key=os.environ.get('OPENAI_API_KEY'))
            
            response = openai_client.process_questionnaire(
                custom_question,
                context,
                vessel_category.name
            )
            
            # We don't save custom questions to the database as they're not part of the predefined questionnaire
            # But we could add a flag to Question model to indicate custom questions if needed
            
            # Return the AI response
            return JsonResponse({
                'ai_response': response['ai_response']
            })
            
        except Exception as e:
            # Log the detailed error
            import traceback
            traceback.print_exc()
            
            # Return a more detailed error message
            error_message = f"Error processing custom question: {str(e)}"
            print(error_message)
            
            return JsonResponse({
                'error': error_message
            }, status=500)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({
            'error': f'Error processing custom question: {str(e)}'
        }, status=500)
