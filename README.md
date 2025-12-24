# Maritime Legislation Readthrough Tool

A Django-based application for the Australian Maritime Safety Authority that automates the legislative readthrough process to extract ship-specific legal requirements.

## Project Overview

This tool helps ship operators quickly identify relevant regulations by asking a limited set of questions related to vessel type, operation, and compliance factors. The system provides a tailored interface that streamlines the interpretation of complex maritime legislation, improving efficiency and reducing ambiguity.

## Features

- **User Authentication**: Optional login for administrators and users
- **Document Management**: Upload and process maritime legislation documents (PDF format) ***[New: Single and Bulk upload feature]***
- **Vessel Categories**: Support for different vessel types (Fishing, Passenger, Non-Passenger, Hire and Drive)
- **Questionnaire System**: Dynamic questionnaires based on vessel category
- **OpenAI Integration**: Uses OpenAI API to analyze documents and provide relevant regulatory information
- **Hierarchical Results**: Displays results organized by legislation, regulations, and marine orders
- **Response Caching**: Redis-based caching system to improve performance and reduce API calls
- **Individual Question Processing**: Process questions one at a time via AJAX for better user experience

## Technology Stack

- **Backend**: Django 4.2.4, Python 3.x
- **Database**: SQLite (can be migrated to PostgreSQL for production)
- **Frontend**: Django Templates, Bootstrap 5, JavaScript
- **PDF Processing**: PyPDF2
- **AI Integration**: OpenAI API (v1.69.0)
- **Caching**: Redis, django-redis

## Installation

### Prerequisites

- Python 3.x
- Redis Server (for caching)

### Redis Installation

#### Ubuntu/Debian
```bash
sudo apt update
sudo apt install redis-server
sudo systemctl enable redis-server  # Start Redis on boot
sudo systemctl start redis-server   # Start Redis now
```

#### macOS (using Homebrew)
```bash
brew install redis
brew services start redis  # Start Redis now and on boot
```

#### Verify Redis Installation
```bash
redis-cli ping
```
Should return `PONG` if Redis is running correctly.

### Application Setup

1. Clone the repository:
   ```bash
   git clone <repository-url>
   cd readthrough-tool
   ```

2. Create a virtual environment and activate it:
   ```bash
   python -m venv venv
   source venv/bin/activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Create a `.env` file based on `.env.example` and add your OpenAI API key and Redis URL:
   ```bash
   cp .env.example .env
   # Edit .env file to add:
   # OPENAI_API_KEY=your_openai_api_key
   # REDIS_URL=redis://127.0.0.1:6379/1
   ```

5. Run migrations:
   ```bash
   python manage.py migrate
   ```

6. Create a superuser:
   ```bash
   python manage.py createsuperuser
   ```

7. Run the development server:
   ```bash
   python manage.py runserver
   ```

8. Access the application at http://localhost:8000

## Initial Setup

After installation, you need to:

1. Log in as an administrator
2. Upload documents (PDF format)
3. Create vessel categories through the admin interface
4. Create questionnaires for each vessel category

## Cache Clear Manual
```bash
python manage.py clear_cache
```

## Usage Flow

1. Users select a vessel category
2. Users answer questionnaire questions about their vessel
   - Users can process individual questions or all questions at once
3. The system processes the responses using OpenAI API and the uploaded documents
   - Responses are cached to improve performance for repeated questions
4. Users receive tailored regulatory information organized by legislation type

## Performance Optimizations

The application includes several optimizations to improve response time:

1. **Redis Caching**: Responses from OpenAI are cached to prevent redundant API calls
2. **Context Optimization**: Document context is reduced and focused on the most relevant sections
3. **Model Selection**: Uses GPT-3.5-turbo instead of GPT-4 for faster responses
4. **AJAX Processing**: Individual questions can be processed independently
5. **Paragraph Scoring**: Only the most relevant paragraphs are included in the context

## Troubleshooting

### Redis Connection Issues

If you encounter Redis connection issues:

1. Verify Redis is running:
   ```bash
   redis-cli ping
   ```

2. Check your Redis URL in the `.env` file:
   ```
   REDIS_URL=redis://127.0.0.1:6379/1
   ```

3. If using a different port or authentication, update the URL accordingly:
   ```
   REDIS_URL=redis://:password@hostname:port/db_number
   ```

### OpenAI API Issues

1. Verify your API key is correct in the `.env` file
2. Check for rate limiting or quota issues in your OpenAI dashboard
3. The application will fall back to non-cached responses if the API fails

## Project Structure

- `accounts/`: User authentication app
- `core/`: Main application functionality
  - Document management
  - Vessel categories
  - Questionnaires
  - OpenAI integration
  - PDF processing
  - Caching
- `templates/`: HTML templates
- `static/`: Static files (CSS, JS, images)
- `media/`: Uploaded documents
- `readthrough_system/`: Django project settings and configuration
- `requirements.txt`: Python dependencies
- `setup.sh`: Setup script
- `.env.example`: Environment variable example file
