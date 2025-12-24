#!/bin/bash

# Setup script for Maritime Legislation Readthrough Tool

echo "Setting up Maritime Legislation Readthrough Tool..."

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Run migrations
echo "Running migrations..."
python manage.py makemigrations
python manage.py migrate

# Set up initial data
echo "Setting up initial data..."
python setup_initial_data.py

# Create .env file if it doesn't exist
if [ ! -f ".env" ]; then
    echo "Creating .env file..."
    cp .env.example .env
    echo "Please edit the .env file to add your OpenAI API key."
fi

echo "Setup complete!"
echo "To run the development server:"
echo "1. Activate the virtual environment: source venv/bin/activate"
echo "2. Run the server: python manage.py runserver"
echo "3. Access the application at http://localhost:8000"
echo "4. Login with username: admin, password: adminpassword"
