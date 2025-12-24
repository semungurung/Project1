import os
import openai
import hashlib
import json
import re
from django.conf import settings
from django.core.cache import cache
from .document_cache import DocumentCache

class OpenAIClient:
    def __init__(self, api_key=None):
        """Initialize the OpenAI client with the API key"""
        self.api_key = api_key or os.environ.get('OPENAI_API_KEY')
        if not self.api_key:
            raise ValueError("OpenAI API key is required")
        
        self.client = openai.OpenAI(api_key=self.api_key)
        self.cache_timeout = 60 * 60 * 24  # 24 hours cache
    
    def process_questionnaire(self, question_text, context, vessel_category):
        """
        Process a questionnaire question using the OpenAI API with chunked context
        
        Args:
            question_text (str): The question text
            context (str): The context from processed documents
            vessel_category (str): The vessel category name
            
        Returns:
            dict: A dictionary containing the AI response and categorized content
        """
        try:
            cached_response = DocumentCache.get_cached_response(question_text, vessel_category)
            if cached_response:
                print(f"\n\n========== USING CACHED RESPONSE ==========")
                print(f"Question: {question_text}")
                print(f"Vessel category: {vessel_category}")
                print(f"Found cached response from previous processing")
                print(f"==============================================\n\n")
                return cached_response
            
            print("\n\n========== OPENAI CLIENT DEBUG INFO ==========")
            print(f"Question: {question_text}")
            print(f"Vessel category: {vessel_category}")
            print(f"Context length: {len(context)} characters")
            print(f"No cached response found, processing with OpenAI API")
            
            doc_types = {}
            doc_titles_by_type = {}
            
            for doc_type in ["legislation", "regulation", "marine_order"]:
                # Initialize the document type counters
                doc_types[doc_type] = 0
                doc_titles_by_type[doc_type] = []
                
                # Find the section for this document type
                section_marker = f"--- DOCUMENTS OF TYPE: {doc_type.upper()} ---"
                section_start = context.find(section_marker)
                
                if section_start != -1:
                    # Find the end of this section (start of next section or end of context)
                    next_section = context.find("--- DOCUMENTS OF TYPE:", section_start + len(section_marker))
                    section_end = next_section if next_section != -1 else len(context)
                    section_content = context[section_start:section_end]
                    
                    # Extract document titles from this section
                    import re
                    titles = re.findall(r"FROM DOCUMENT: (.+?)\n", section_content)
                    doc_types[doc_type] = len(titles)
                    doc_titles_by_type[doc_type] = titles
            
            print(f"Document types in context: {doc_types}")
            
            # Print all document titles by type
            total_docs = sum(doc_types.values())
            print(f"Documents in context ({total_docs}):")
            for doc_type, titles in doc_titles_by_type.items():
                if titles:
                    print(f"  {doc_type.upper()} documents:")
                    for title in titles:
                        print(f"    - {title}")
            
            # Always process all documents, regardless of size
            # We'll use the chunking approach to handle large contexts
            print("Processing all documents to ensure comprehensive analysis")
            ai_response = self._process_large_context(question_text, context, vessel_category)
            
            print("==============================================\n\n")
            
            # Parse the response and cache it for future use
            parsed_response = self._parse_response(ai_response)
            
            # Cache the response using DocumentCache
            DocumentCache.cache_response(question_text, vessel_category, parsed_response)
            
            return parsed_response
            
        except Exception as e:
            print(f"Error processing questionnaire: {str(e)}")
            return {
                'ai_response': f"Error processing question: {str(e)}",
                'legislation_content': None,
                'regulation_content': None,
                'marine_order_content': None
            }
            
    def _process_large_context(self, question_text, context, vessel_category):
        """
        Process a large context by splitting it into chunks and synthesizing the results
        
        Args:
            question_text (str): The question text
            context (str): The full context
            vessel_category (str): The vessel category
            
        Returns:
            str: The synthesized AI response
        """
        # Split context by document type sections
        sections = []
        section_markers = re.findall(r"--- DOCUMENTS OF TYPE: ([A-Z_]+) ---", context)
        
        for i, marker in enumerate(section_markers):
            section_start = context.find(f"--- DOCUMENTS OF TYPE: {marker} ---")
            
            # Find the end of this section (start of next section or end of context)
            if i < len(section_markers) - 1:
                next_marker = section_markers[i + 1]
                section_end = context.find(f"--- DOCUMENTS OF TYPE: {next_marker} ---")
            else:
                section_end = len(context)
            
            # Extract the section content
            section_content = context[section_start:section_end]
            sections.append({
                "type": marker.lower(),
                "content": section_content
            })
        
        print(f"Split context into {len(sections)} sections by document type")
        
        # Process each section separately
        section_responses = []
        
        for section in sections:
            section_type = section["type"]
            section_content = section["content"]
            
            # Skip empty sections
            if len(section_content.strip()) < 100:
                continue
                
            print(f"Processing {section_type} section ({len(section_content)} chars)")
            
            # Check if section is too large for a single API call
            # Approximate token count (rough estimate: 1 token ≈ 4 chars)
            estimated_tokens = len(section_content) / 4
            max_tokens_per_call = 100000  # Safe limit for GPT-4o
            
            if estimated_tokens < max_tokens_per_call:
                # Process section in a single API call
                print(f"Processing {section_type} section in a single API call")
                
                # Create a prompt for this section only
                section_prompt = f"""You are a maritime legal expert assistant. Your task is to analyze ONLY the {section_type} documents provided below regarding maritime regulations for a **{vessel_category}** vessel.

                **Question:** {question_text}

                Use the following context from {section_type} documents to extract relevant information:

                {section_content}

                Provide ONLY the relevant information from these {section_type} documents that answers the question. Be concise but thorough. Include section numbers and direct quotes when helpful. If there is no relevant information in these documents, state that clearly.
                """
                
                try:
                    response = self.client.chat.completions.create(
                        model="gpt-4.1-mini",
                        messages=[
                            {"role": "system", "content": f"You are analyzing {section_type} documents to extract information relevant to the question."},
                            {"role": "user", "content": section_prompt}
                        ],
                        temperature=0.2,
                        max_tokens=1000,
                    )
                    
                    section_response = {
                        "type": section_type,
                        "content": response.choices[0].message.content.strip()
                    }
                    section_responses.append(section_response)
                    print(f"Received response for {section_type} section ({len(section_response['content'])} chars)")
                except Exception as e:
                    print(f"Error processing {section_type} section: {str(e)}")
                    section_responses.append({
                        "type": section_type,
                        "content": f"Error analyzing {section_type} documents: {str(e)}"
                    })
            else:
                # Section is too large, need to split it further by document
                print(f"{section_type} section too large ({len(section_content)} chars), splitting by document")
                
                # Extract document titles and their content
                document_pattern = r"FROM DOCUMENT: (.+?)\n\n(.*?)(?=FROM DOCUMENT:|$)"
                document_matches = re.findall(document_pattern, section_content, re.DOTALL)
                
                if not document_matches:
                    print(f"Could not identify individual documents in {section_type} section")
                    section_responses.append({
                        "type": section_type,
                        "content": f"Error: {section_type} section too large to process and could not be split by document."
                    })
                    continue
                
                print(f"Found {len(document_matches)} documents in {section_type} section")
                
                # Process each document separately
                document_responses = []
                
                for doc_title, doc_content in document_matches:
                    doc_title = doc_title.strip()
                    doc_content = doc_content.strip()
                    
                    if not doc_content:
                        continue
                        
                    print(f"Processing document: {doc_title} ({len(doc_content)} chars)")
                    
                    # Create a prompt for this document only
                    doc_prompt = f"""You are a maritime legal expert assistant. Your task is to analyze the following {section_type} document regarding maritime regulations for a **{vessel_category}** vessel:

                    Document: {doc_title}

                    **Question:** {question_text}

                    Use the following content from this document to extract relevant information:

                    {doc_content}

                    Provide ONLY the relevant information from this document that answers the question. Be concise but thorough. Include section numbers and direct quotes when helpful. If there is no relevant information in this document, state that clearly.
                    """
                    
                    try:
                        # Check if document is still too large
                        if len(doc_content) / 4 > max_tokens_per_call:
                            print(f"Document {doc_title} is too large ({len(doc_content)} chars), extracting key sections")
                            # Extract most relevant parts (first 1/3 and last 1/3 of the document)
                            first_third = doc_content[:len(doc_content)//3]
                            last_third = doc_content[-len(doc_content)//3:]
                            doc_content = f"{first_third}\n\n[...middle section omitted due to length...]\n\n{last_third}"
                            
                            doc_prompt = f"""You are a maritime legal expert assistant. Your task is to analyze parts of the following {section_type} document regarding maritime regulations for a **{vessel_category}** vessel:

                            Document: {doc_title}

                            **Question:** {question_text}

                            Use the following excerpts from this document to extract relevant information:

                            {doc_content}

                            Provide ONLY the relevant information from these excerpts that answers the question. Be concise but thorough. Include section numbers and direct quotes when helpful. If there is no relevant information in these excerpts, state that clearly.
                            """
                        
                        response = self.client.chat.completions.create(
                            model="gpt-4.1-mini",
                            messages=[
                                {"role": "system", "content": f"You are analyzing a {section_type} document to extract information relevant to the question."},
                                {"role": "user", "content": doc_prompt}
                            ],
                            temperature=0.2,
                            max_tokens=1000,
                        )
                        
                        doc_response = {
                            "title": doc_title,
                            "content": response.choices[0].message.content.strip()
                        }
                        document_responses.append(doc_response)
                        print(f"Received response for document: {doc_title} ({len(doc_response['content'])} chars)")
                    except Exception as e:
                        print(f"Error processing document {doc_title}: {str(e)}")
                        document_responses.append({
                            "title": doc_title,
                            "content": f"Error analyzing document: {str(e)}"
                        })
                
                # Combine document responses for this section
                if document_responses:
                    combined_content = f"Analysis of {section_type} documents:\n\n"
                    
                    for doc_response in document_responses:
                        combined_content += f"Document: {doc_response['title']}\n"
                        combined_content += f"{doc_response['content']}\n\n"
                    
                    section_responses.append({
                        "type": section_type,
                        "content": combined_content
                    })
                    print(f"Combined {len(document_responses)} document responses for {section_type} section")
                else:
                    section_responses.append({
                        "type": section_type,
                        "content": f"No relevant information found in {section_type} documents."
                    })
        
        # Synthesize the section responses into a final answer

        
        synthesis_prompt = f"""You are a maritime legal expert assistant. Your task is to synthesize the following analyses into a comprehensive answer to this question about maritime regulations for a **{vessel_category}** vessel:

        **Question:** {question_text}

        You have separate analyses for different types of maritime documents:

        """
        
        for response in section_responses:
            synthesis_prompt += f"\n--- {response['type'].upper()} ANALYSIS ---\n{response['content']}\n\n"
        
        synthesis_prompt += """
        Synthesize these analyses into a comprehensive, highly structured answer with exactly three sections. Your response must be exceptionally well-formatted using advanced markdown styling for optimal display:

        # Maritime Regulations Analysis

        ## Legislation
        Summarize all relevant legislative information that directly answers the question. Structure this section with:
        - A clear introductory paragraph that summarizes key points
        - Well-organized subsections with level 3 headings (###) for different aspects
        - Properly formatted bullet points for listing requirements or provisions
        - Direct quotes in italics with quotation marks
        - Important terms or concepts in **bold**
        - Tables for comparing multiple related requirements (if applicable)

        ## Regulations
        Summarize all relevant regulation content that directly answers the question. Follow the same structured approach:
        - Begin with a concise overv
        - Use level 3 headings (###) to organize different regulation aspects
        - Format regulation numbers as inline code (e.g., `Regulation 12`)iew paragraph
        - Use bullet points for distinct requirements
        - Highlight critical compliance information in **bold**
        - Use blockquotes (> ) for emphasizing important regulatory statements
        - Include a summary paragraph at the end of this section

        ## Marine Orders
        Summarize all relevant marine order information that directly answers the question. Maintain the same high-quality formatting:
        - Start with a clear introduction to the relevant marine orders
        - Organize with level 3 headings (###) for different order aspects
        - Format order numbers as inline code (e.g., `Marine Order 21`)
        - Use numbered lists (1. 2. 3.) for sequential procedures or requirements
        - Highlight key compliance points in **bold**
        - Use horizontal rules (---) to separate major subsections if needed
        - End with a concise summary of marine order implications
        ## References
        Add a **References** section that shows the sources used to extract the data:
        - For each main section (Legislation, Regulations, Marine Orders), provide the specific source or document name.
        - Include the relevant section, regulation, or order numbers in parentheses after each source (e.g., `Marine Safety Act, Section 12`).
        - Use bullet points to list sources under relevant subheadings.
        - Make this section visually distinct by starting each source list with a level 3 heading (###). 
        ## Summary
        Provide a brief, well-structured conclusion that synthesizes the key points from all three sections and directly addresses the original question.

        **Important guidelines:**

        - NEVER mention document filenames or references (like "NSCV.sectionG1" or "AMSA.123") in your response.

        IMPORTANT FORMATTING RULES:
        - Format the entire response using advanced **Markdown syntax**
        - Ensure perfect, consistent indentation and spacing throughout
        - Use blank lines between paragraphs and before/after headings, lists, and code blocks
        - Format each bullet point with a space after the marker (e.g., "* Item" not "*Item")
        - Use horizontal rules (---) to create clear visual separation between major sections
        - Apply consistent heading levels (# for title, ## for main sections, ### for subsections)
        - Use tables with proper alignment for presenting comparative information
        - Apply code formatting for section/regulation numbers and technical terms
        - Use bold, italic, and other emphasis consistently and purposefully
        - Ensure the document has a professional, visually structured appearance
        """
        
        try:
            print("Synthesizing final response")
            synthesis_response = self.client.chat.completions.create(
                model="gpt-4.1-mini",
                messages=[
                    {"role": "system", "content": "You are synthesizing multiple document analyses into a comprehensive answer."},
                    {"role": "user", "content": synthesis_prompt}
                ],
                temperature=0.2,
                max_tokens=2000,
            )
            
            return synthesis_response.choices[0].message.content.strip()
            
        except Exception as e:
            print(f"Error synthesizing final response: {str(e)}")
            
            # Fallback: concatenate section responses
            fallback_response = "Legislation\n"
            fallback_response += next((r["content"] for r in section_responses if r["type"] == "legislation"), "No information found for legislation.")
            
            fallback_response += "\n\nRegulations\n"
            fallback_response += next((r["content"] for r in section_responses if r["type"] == "regulation"), "No information found for regulations.")
            
            fallback_response += "\n\nMarine Orders\n"
            fallback_response += next((r["content"] for r in section_responses if r["type"] == "marine_order"), "No information found for marine orders.")
            
            return fallback_response
    
    def _generate_cache_key(self, question_text, context, vessel_category):
        """
        Generate a cache key based on the inputs
        """
        combined = f"{question_text}|{vessel_category}|{context}"
        return f"openai_response_{hashlib.md5(combined.encode()).hexdigest()}"
    
    def _create_prompt(self, question_text, context, vessel_category):
        """
        Create an optimized prompt for the OpenAI API with Markdown-formatted output
        """
        return f"""You are a maritime legal expert assistant. Your task is to answer the following question regarding maritime regulations for a {vessel_category} vessel:

        Question: {question_text}

        Use the following context from maritime legislation and regulations to provide a well structured answer:

        {context}

        Structure your response in exactly three sections: **Legislation**, **Regulations**, and **Marine Orders**.

        **Legislation**  
        Summarize all relevant legislative information that directly answers the question:

        - Write as a cohesive paragraph where possible; use bullet points only for multiple distinct requirements.
        - Include section numbers (e.g., `Section 88 requires...`) and direct quotes in quotation marks when they add clarity.
        - Explain what the requirements mean for {vessel_category} vessel operators.
        - Synthesize all relevant legislation documents into a complete, coherent response.
        - IMPORTANT: You must provide information from the context even if it's only tangentially related to the question. Only use "No information found for legislation" as an absolute last resort when there is truly nothing in the context that could possibly be relevant.

        **Regulations**  
        Summarize all relevant regulation content that directly answers the question:

        - Follow the same formatting rules as in the Legislation section.
        - Include regulation numbers (e.g., `Regulation 12 specifies...`) and quotes when helpful.
        - Clarify the implications for {vessel_category} vessel operators.
        - IMPORTANT: You must provide information from the context even if it's only tangentially related to the question. Only use "No information found for regulations" as an absolute last resort when there is truly nothing in the context that could possibly be relevant.

        **Marine Orders**  
        Summarize all relevant marine order information that directly answers the question:

        - Follow the same formatting rules as above.
        - Include order numbers (e.g., `Marine Order 21 requires...`) and direct quotes when helpful.
        - Explain how the requirements affect {vessel_category} vessel operators.
        - IMPORTANT: You must provide information from the context even if it's only tangentially related to the question. Only use "No information found for marine order" as an absolute last resort when there is truly nothing in the context that could possibly be relevant.

        **Important guidelines:**

        - NEVER mention document filenames or references (like "NSCV.sectionG1" or "AMSA.123") in your response.
        - Be VERY flexible in determining relevance - if there's ANY information in the context that could possibly relate to the question, include it.
        - For training, certification, or safety equipment questions, focus specifically on those topics.
        - ALWAYS provide a substantive response in each section. If information is only tangentially related, explain how it might apply to the question.
        - Each section must be present, and should contain substantive information whenever possible.
        - "No information found" should be used ONLY when there is absolutely NOTHING in the context that could possibly be relevant.
        - If you're unsure if information is relevant, include it anyway and explain how it might relate to the question.

        IMPORTANT FORMATTING RULES:
        - Format your entire response using valid **Markdown syntax**
        - Always insert a blank line between paragraphs and the first bullet.
        - Each bullet point must begin on a new line and start with "* ".
        - Do not include bullet points directly after a sentence — always finish the paragraph, add a blank line, then start the list.
        - Use double line breaks between paragraphs.
        - Use bold for section headings (`**Legislation**`)
        - Use bullet points where appropriate
        - Use inline code for section or regulation numbers (e.g., `Section 88`)
        - Use quotation marks for direct quotes
        - Ensure the output renders cleanly in any Markdown viewer (no raw formatting characters)

        Ensure all information is accurate and derived only from the provided context.
        """

    
    def _parse_response(self, ai_response):
        """
        For testing purposes, this method now returns the original AI response without any parsing
        or section extraction. Only a single raw response is returned instead of duplicating
        the content across multiple fields.
        """
        print("\n\n========== TESTING MODE: SHOWING RAW RESPONSE ==========")
        print(f"Original response length: {len(ai_response)} characters")
        print(f"First 200 chars: {ai_response[:200]}...")
        print(f"Last 200 chars: ...{ai_response[-200:]}")
        
        # For testing: Only include the raw response in ai_response field
        # Set other content fields to None to avoid duplication
        parsed = {
            'ai_response': ai_response,  # Raw response
            'legislation_content': None,  # No duplicate content
            'regulation_content': None,  # No duplicate content
            'marine_order_content': None,  # No duplicate content
            'debug_info': "TESTING MODE: Showing single raw response without any parsing or section extraction"
        }
        
        print("TESTING MODE: Bypassing all section extraction logic")
        print("TESTING MODE: Only returning a single raw response")
        print("==========================================================\n\n")
        
        return parsed
    
    def _remove_document_references(self, text):
        """
        Remove document references from text
        
        Args:
            text (str): The text to process
            
        Returns:
            str: The text with document references removed
        """
        if not text:
            return text
        
        # Simple pattern to match document references with dots (e.g., NSCV.sectionG1)
        text = re.sub(r'\b[A-Z]+\.[A-Za-z0-9]+\b', '', text)
        
        # Clean up any double spaces created by the replacements
        text = re.sub(r'\s+', ' ', text)
        
        return text.strip()
