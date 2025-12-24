#!/usr/bin/env python
"""
Script to set up initial data for the Maritime Legislation Readthrough Tool.
This includes vessel categories and questionnaires.

Usage:
    python setup_initial_data.py
"""

import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'readthrough_system.settings')
django.setup()

from django.contrib.auth.models import User
from core.models import VesselCategory, Questionnaire, Section, Question

def create_vessel_categories():
    """Create vessel categories"""
    categories = [
        {
            'name': 'Fishing Vessel',
            'description': 'Vessels used for commercial fishing activities, including trawlers, longliners, and other fishing boats.'
        },
        {
            'name': 'Passenger Vessel',
            'description': 'Vessels designed to carry passengers, including ferries, cruise ships, and tour boats.'
        },
        {
            'name': 'Non-Passenger Vessel',
            'description': 'Commercial vessels not designed for passenger transport, including cargo ships, tankers, and supply vessels.'
        },
        {
            'name': 'Hire and Drive Vessel',
            'description': 'Vessels available for hire and self-operation, including charter boats and rental watercraft.'
        }
    ]
    
    created_categories = []
    for category_data in categories:
        category, created = VesselCategory.objects.get_or_create(
            name=category_data['name'],
            defaults={'description': category_data['description']}
        )
        created_categories.append((category, created))
        
        if created:
            print(f"Created vessel category: {category.name}")
        else:
            print(f"Vessel category already exists: {category.name}")
    
    return created_categories

def create_questionnaires(categories):
    """Create questionnaires for each vessel category"""
    for category, _ in categories:
        questionnaire, created = Questionnaire.objects.get_or_create(
            vessel_category=category,
            defaults={
                'title': f'{category.name} Regulatory Questionnaire',
                'description': f'Answer the following questions to receive tailored regulatory information for your {category.name.lower()}.'
            }
        )
        
        if created:
            print(f"Created questionnaire for {category.name}")
        else:
            print(f"Questionnaire already exists for {category.name}")
        
        # Create questions for each questionnaire based on vessel type
        if category.name == 'Fishing Vessel':
            create_fishing_vessel_questions(questionnaire)
        else:
            # For other vessel types, create placeholder questions
            create_placeholder_questions(questionnaire, category.name)

def create_fishing_vessel_questions(questionnaire):
    """Create questions for fishing vessel questionnaire based on provided sections"""
    
    # Delete existing questions and sections for this questionnaire
    print(f"Deleting existing questions and sections for Fishing Vessel questionnaire...")
    Question.objects.filter(questionnaire=questionnaire).delete()
    Section.objects.filter(questionnaire=questionnaire).delete()
    
    # Updated questionnaire sections and questions
    sections_data = {
        'Safety and Equipment': [
            'What are the mandatory safety equipment requirements for my vessel size and type?',
            'How often do I need to inspect and service my life-saving equipment?',
            'What are the regulations for carrying fire extinguishers onboard fishing vessels?',
            'Are there specific requirements for navigation lights on fishing vessels?',
            'What training or certification is required for operating safety equipment on a fishing vessel?'
        ],
        'Legislation and Compliance': [
            'What are the legal requirements for reporting accidents or incidents at sea?',
            'What penalties apply if I fail to comply with fishing safety regulations?',
            'How do I register my vessel under Australian maritime law?',
            'What are my obligations under the Marine Safety (Domestic Commercial Vessel) National Law Act 2012?',
            'Are there specific rules for fishing near marine parks or protected areas?'
        ],
        'Fishing Operations': [
            'What are the rules regarding the use of nets and other fishing gear?',
            'How do I ensure compliance with size and catch limits for different fish species?',
            'Are there any seasonal restrictions or prohibited areas for fishing in my region?',
            'What documentation do I need to legally transport and sell my catch?',
            'How do I apply for or renew a commercial fishing license?'
        ],
        'Marine Orders and Regulations': [
            'What Marine Orders are relevant to fishing vessels, and how do I comply with them?',
            'Are there specific stability and seaworthiness requirements for fishing vessels?',
            'How do I prepare for a vessel inspection by AMSA or other regulatory authorities?',
            'What are the navigation and communication equipment requirements for fishing vessels under Marine Orders?',
            'How do the International Regulations for Preventing Collisions at Sea (COLREGs) apply to fishing operations?'
        ]
    }
    
    # Create sections first
    section_objects = {}
    for i, (section_name, _) in enumerate(sections_data.items()):
        section, created = Section.objects.get_or_create(
            questionnaire=questionnaire,
            name=section_name,
            defaults={'order': i}
        )
        section_objects[section_name] = section
        
        if created:
            print(f"Created section: {section.name}")
        else:
            print(f"Section already exists: {section.name}")
    
    # Create questions for each section
    for section_name, questions_list in sections_data.items():
        section = section_objects[section_name]
        
        for i, question_text in enumerate(questions_list):
            question, created = Question.objects.get_or_create(
                questionnaire=questionnaire,
                section=section,
                text=question_text,
                defaults={'order': i}
            )
            
            if created:
                print(f"Created question: {question.text[:30]}...")
            else:
                print(f"Question already exists: {question.text[:30]}...")

def create_placeholder_questions(questionnaire, category_name):
    """Create placeholder questions for other vessel types"""
    
    # Delete existing questions and sections for this questionnaire
    print(f"Deleting existing questions and sections for {category_name} questionnaire...")
    Question.objects.filter(questionnaire=questionnaire).delete()
    Section.objects.filter(questionnaire=questionnaire).delete()
    
    # Define sections and questions based on vessel type
    if category_name == 'Passenger Vessel':
        sections_data = {
            'Safety and Equipment': [
                'What safety equipment is required on a passenger vessel based on its capacity?',
                'How often must life jackets and life rafts be inspected and serviced?',
                'What are the fire safety requirements for passenger vessels, including fire alarms and suppression systems?',
                'What are the requirements for medical kits and first-aid training for crew members?',
                'How do I ensure my vessel meets stability and seaworthiness standards for carrying passengers?'
            ],
            'Legislation and Compliance': [
                'What are the licensing requirements for operating a passenger vessel?',
                'How do I comply with passenger capacity limits under maritime regulations?',
                'What are my legal obligations regarding passenger safety and liability?',
                'What procedures must be followed in the event of an accident or emergency involving passengers?',
                'How do I ensure compliance with the Marine Safety (Domestic Commercial Vessel) National Law Act 2012?'
            ],
            'Passenger Services and Operations': [
                'What documentation must I provide to passengers before and during a voyage?',
                'Are there specific rules for embarking and disembarking passengers at ports?',
                'What accessibility requirements must be met for passengers with disabilities?',
                'How do I handle complaints or disputes from passengers under maritime law?',
                'What are the requirements for food and beverage services onboard passenger vessels?'
            ],
            'Marine Orders and Regulations': [
                'Which Marine Orders are relevant to passenger vessels, and how do I comply with them?',
                'What navigation and communication equipment must be installed on a passenger vessel?',
                'What are the legal requirements for crew qualifications and training for passenger vessels?',
                'How do I prepare for and pass AMSA inspections for passenger vessels?',
                'What are the environmental compliance requirements for passenger vessels, such as waste management and emissions?'
            ]
        }
    elif category_name == 'Non-Passenger Vessel':
        sections_data = {
            'Safety and Equipment': [
                'What safety equipment is mandatory for non-passenger vessels based on their size and purpose?',
                'What are the inspection and maintenance requirements for firefighting equipment on non-passenger vessels?',
                'Are there specific requirements for crew survival gear on non-passenger vessels operating in remote areas?',
                'What are the rules for maintaining vessel stability and preventing cargo shifts?',
                'What navigation lights and signals are required for non-passenger vessels?'
            ],
            'Legislation and Compliance': [
                'How do I register a non-passenger vessel under Australian law?',
                'What are the licensing and certification requirements for operating a non-passenger vessel?',
                'What penalties exist for non-compliance with maritime safety regulations?',
                'What are the legal requirements for reporting incidents, accidents, or collisions involving non-passenger vessels?',
                'What are the obligations under the Marine Safety (Domestic Commercial Vessel) National Law Act 2012 for non-passenger vessels?'
            ],
            'Operational Requirements': [
                'What are the rules for transporting hazardous materials or dangerous goods on non-passenger vessels?',
                'What are the speed and operational restrictions in ports and inland waterways for non-passenger vessels?',
                'What are the manning and crew qualifications required for operating non-passenger vessels?',
                'How do I ensure compliance with vessel emissions and environmental standards?',
                'What are the legal requirements for securing and documenting cargo loads?'
            ],
            'Marine Orders and Regulations': [
                'Which Marine Orders apply to non-passenger vessels, and what are their key provisions?',
                'What are the inspection and certification requirements for load lines and tonnage measurement on non-passenger vessels?',
                'What are the legal requirements for communication systems on non-passenger vessels?',
                'How do the International Regulations for Preventing Collisions at Sea (COLREGs) apply to non-passenger vessel operations?',
                'How do I prepare my non-passenger vessel for AMSA inspections or audits?'
            ]
        }
    elif category_name == 'Hire and Drive Vessel':
        sections_data = {
            'Safety and Equipment': [
                'What safety equipment must be provided on a hire-and-drive vessel?',
                'Are life jackets required for all passengers, and what standards must they meet?',
                'What are the requirements for fire extinguishers and emergency signaling devices on hire-and-drive vessels?',
                'How do I check if a hire-and-drive vessel is seaworthy before use?',
                'What should I do in case of an emergency while operating a hire-and-drive vessel?'
            ],
            'Legislation and Compliance': [
                'What are the licensing requirements for operating a hire-and-drive vessel?',
                'Are there specific restrictions on where hire-and-drive vessels can operate?',
                'What are the rules for operating hire-and-drive vessels at night?',
                'What are the legal obligations of the operator or renter regarding vessel damage or loss?',
                'How do I ensure compliance with the Marine Safety (Domestic Commercial Vessel) National Law Act 2012 for hire-and-drive vessels?'
            ],
            'Operational Requirements': [
                'What are the speed limits and no-wake zones applicable to hire-and-drive vessels?',
                'How many passengers can a hire-and-drive vessel legally carry?',
                'Are there restrictions on towing activities, such as water skiing or tubing, with a hire-and-drive vessel?',
                'What documentation or briefing must the hirer receive before taking control of the vessel?',
                'What is the procedure for reporting accidents or incidents while using a hire-and-drive vessel?'
            ],
            'Marine Orders and Regulations': [
                'What Marine Orders are relevant to the operation of hire-and-drive vessels?',
                'What are the navigation and communication equipment requirements for hire-and-drive vessels?',
                'Are there environmental regulations, such as waste disposal or fuel handling, that apply to hire-and-drive vessels?',
                'How do I ensure the hire-and-drive vessel complies with load and stability requirements?',
                'What are the legal responsibilities of the owner or operator when renting out a hire-and-drive vessel?'
            ]
        }
    else:
        # Fallback for any other vessel types
        sections_data = {
            'Vessel Information': [
                'What is the length of your vessel?',
                'What is the gross tonnage of your vessel?',
                'What is the classification of your vessel?',
                'What is the operational area of your vessel?',
                'What is the maximum number of persons allowed on your vessel?'
            ],
            'Safety Requirements': [
                'What safety equipment is required for your vessel?',
                'What are the fire safety requirements for your vessel?',
                'What are the emergency procedure requirements for your vessel?',
                'What are the communication equipment requirements for your vessel?',
                'What are the navigation equipment requirements for your vessel?'
            ],
            'Operational Requirements': [
                'What are the crewing requirements for your vessel?',
                'What are the qualification requirements for crew on your vessel?',
                'What are the maintenance requirements for your vessel?',
                'What are the record-keeping requirements for your vessel?',
                'What are the reporting requirements for incidents involving your vessel?'
            ]
        }
    
    # Create sections first
    section_objects = {}
    for i, (section_name, _) in enumerate(sections_data.items()):
        section, created = Section.objects.get_or_create(
            questionnaire=questionnaire,
            name=section_name,
            defaults={'order': i}
        )
        section_objects[section_name] = section
        
        if created:
            print(f"Created section: {section.name}")
        else:
            print(f"Section already exists: {section.name}")
    
    # Create questions for each section
    for section_name, questions_list in sections_data.items():
        section = section_objects[section_name]
        
        for i, question_text in enumerate(questions_list):
            question, created = Question.objects.get_or_create(
                questionnaire=questionnaire,
                section=section,
                text=question_text,
                defaults={'order': i}
            )
            
            if created:
                print(f"Created question: {question.text[:30]}...")
            else:
                print(f"Question already exists: {question.text[:30]}...")

def create_superuser():
    """Create a superuser if one doesn't exist"""
    if not User.objects.filter(is_superuser=True).exists():
        User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='adminpassword'
        )
        print("Created superuser: admin (password: adminpassword)")
    else:
        print("Superuser already exists")

def main():
    """Main function to set up initial data"""
    print("Setting up initial data for Maritime Legislation Readthrough Tool...")
    
    # Create superuser
    create_superuser()
    
    # Create vessel categories
    categories = create_vessel_categories()
    
    # Create questionnaires and questions
    create_questionnaires(categories)
    
    print("Initial data setup complete!")

if __name__ == '__main__':
    main()
