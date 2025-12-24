import os
import io
import PyPDF2
from django.conf import settings
from .models import Document, ProcessedContent

class PDFProcessor:
    @staticmethod
    def extract_text_from_pdf(pdf_file):
        try:
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            
            text = ""
            for page_num in range(len(pdf_reader.pages)):
                page = pdf_reader.pages[page_num]
                text += page.extract_text() + "\n\n"
            
            return text
        except Exception as e:
            raise Exception(f"Error extracting text from PDF: {str(e)}")
    
    @staticmethod
    def process_document(document):
        """
        Process a document and store its content
        
        Args:
            document: A Document model instance
            
        Returns:
            bool: True if processing was successful, False otherwise
        """
        try:
            with document.file.open('rb') as pdf_file:
                text = PDFProcessor.extract_text_from_pdf(pdf_file)
            
            document_type = document.document_type
            
            ProcessedContent.objects.create(
                document=document,
                content=text,
                document_type=document_type
            )
            
            document.processed = True
            document.save()
            
            return True
        except Exception as e:
            print(f"Error processing document {document.id}: {str(e)}")
            return False
    
    @staticmethod
    def get_context_for_question(question_text, vessel_category):
        """
        Get relevant context from processed documents for a question using a chunking approach
        
        Args:
            question_text (str): The question text
            vessel_category (str): The vessel category name
            
        Returns:
            str: The relevant context from documents
        """
        processed_contents = ProcessedContent.objects.all()
        
        if not processed_contents.exists():
            return "No processed documents available."
        
        # Extract keywords for document type prioritization
        question_lower = question_text.lower()
        
        # Group documents by type
        documents_by_type = {
            "legislation": [],
            "regulation": [],
            "marine_order": []
        }
        
        # Organize documents by type
        for content in processed_contents:
            doc_type = content.document_type
            if doc_type in documents_by_type:
                documents_by_type[doc_type].append(content)
            else:
                # Handle documents with types not in our predefined list
                if "legislation" in doc_type.lower():
                    documents_by_type["legislation"].append(content)
                elif "regulation" in doc_type.lower():
                    documents_by_type["regulation"].append(content)
                elif "marine" in doc_type.lower() or "order" in doc_type.lower():
                    documents_by_type["marine_order"].append(content)
                else:
                    # Default to legislation if we can't determine the type
                    documents_by_type["legislation"].append(content)
        
        # Prioritize document types based on question
        document_types = ["legislation", "regulation", "marine_order"]
        
        # If question mentions specific document types, prioritize them
        if "legislation" in question_lower:
            document_types = ["legislation", "regulation", "marine_order"]
        elif "regulation" in question_lower:
            document_types = ["regulation", "legislation", "marine_order"]
        elif "marine order" in question_lower:
            document_types = ["marine_order", "regulation", "legislation"]
        
        # Extract keywords from the question for relevance scoring
        question_keywords = PDFProcessor._extract_keywords(question_text)
        vessel_keywords = [k.lower() for k in vessel_category.lower().split()]
        
        # Chunk and score all documents
        all_chunks = []
        
        # Print debug info header
        print("\n\n========== PDF PROCESSOR DEBUG INFO ==========")
        print(f"Question: {question_text}")
        print(f"Vessel category: {vessel_category}")
        print(f"Question keywords: {question_keywords}")
        
        # Process each document type
        for doc_type in document_types:
            type_documents = documents_by_type[doc_type]
            
            if not type_documents:
                continue
                
            print(f"\nProcessing {len(type_documents)} {doc_type} documents")
            
            # Process each document in this type
            for content in type_documents:
                doc_title = content.document.title
                content_text = content.content
                
                # Skip empty documents
                if not content_text.strip():
                    continue
                
                chunks = PDFProcessor._split_into_chunks(content_text, chunk_size=1000, overlap=200)
                
                scored_chunks = []
                for i, chunk in enumerate(chunks):
                    score = PDFProcessor._score_chunk_relevance(
                        chunk, 
                        question_keywords, 
                        vessel_keywords
                    )
                    
                    if score > 0:
                        scored_chunks.append({
                            "document_title": doc_title,
                            "document_type": doc_type,
                            "chunk_index": i,
                            "text": chunk,
                            "score": score
                        })
                
                # Add the scored chunks to our collection
                all_chunks.extend(scored_chunks)
                
                print(f"- {doc_title}: {len(scored_chunks)}/{len(chunks)} relevant chunks")
        
        # Group chunks by document
        chunks_by_document = {}
        for chunk in all_chunks:
            doc_key = (chunk["document_type"], chunk["document_title"])
            if doc_key not in chunks_by_document:
                chunks_by_document[doc_key] = []
            chunks_by_document[doc_key].append(chunk)
        
        # Sort chunks within each document by relevance score
        for doc_key in chunks_by_document:
            chunks_by_document[doc_key].sort(key=lambda x: x["score"], reverse=True)
        
        # Flatten the chunks, maintaining document order but with most relevant chunks first within each document
        ordered_chunks = []
        
        # Process documents in order of document type priority
        for doc_type in document_types:
            # Get all documents of this type
            docs_of_type = [(dt, title) for dt, title in chunks_by_document.keys() if dt == doc_type]
            
            # Sort documents alphabetically by title for consistent ordering
            docs_of_type.sort(key=lambda x: x[1])
            
            # Add chunks from each document, most relevant first
            for doc_key in docs_of_type:
                # Take all chunks from this document, but limit to a reasonable number if extremely large
                doc_chunks = chunks_by_document[doc_key]
                max_chunks_per_doc = 50  # Adjust based on document size and token limits
                
                if len(doc_chunks) > max_chunks_per_doc:
                    print(f"Limiting {doc_key[1]} to {max_chunks_per_doc} most relevant chunks (out of {len(doc_chunks)})")
                    ordered_chunks.extend(doc_chunks[:max_chunks_per_doc])
                else:
                    ordered_chunks.extend(doc_chunks)
        
        # Build the context from the ordered chunks
        context = ""
        current_doc = None
        current_type = None
        
        for chunk in ordered_chunks:
            # Add document type header if we're switching types
            if current_type != chunk["document_type"]:
                current_type = chunk["document_type"]
                context += f"\n--- DOCUMENTS OF TYPE: {current_type.upper()} ---\n\n"
            
            # Add document title if we're switching documents
            if current_doc != chunk["document_title"]:
                current_doc = chunk["document_title"]
                context += f"FROM DOCUMENT: {current_doc}\n\n"
            
            # Add the chunk text
            context += chunk["text"] + "\n\n"
        
        if not context:
            return "No relevant document content found for this question."
        
        # Print summary information
        print(f"\nIncluded {len(ordered_chunks)} chunks from {len(set(c['document_title'] for c in ordered_chunks))} documents")
        print(f"Total context length: {len(context)} characters")
        
        # Count documents by type in the final context
        doc_counts = {}
        for doc_type in document_types:
            doc_titles = set(c["document_title"] for c in ordered_chunks if c["document_type"] == doc_type)
            doc_counts[doc_type] = len(doc_titles)
        
        print(f"Document counts by type in final context: {doc_counts}")
        
        # List document titles included in context
        print("\nDocuments included in final context:")
        for doc_type in document_types:
            doc_titles = set(c["document_title"] for c in ordered_chunks if c["document_type"] == doc_type)
            if doc_titles:
                print(f"  {doc_type.upper()} documents:")
                for title in doc_titles:
                    chunks_from_doc = [c for c in ordered_chunks if c["document_title"] == title]
                    print(f"    - {title}: {len(chunks_from_doc)} chunks")
        
        print("==============================================\n\n")
        
        return context
    
    @staticmethod
    def _split_into_chunks(text, chunk_size=1000, overlap=200):
        """
        Split text into overlapping chunks
        
        Args:
            text (str): The text to split
            chunk_size (int): The approximate size of each chunk
            overlap (int): The overlap between chunks
            
        Returns:
            list: A list of text chunks
        """
        # Split text into paragraphs
        paragraphs = []
        current_para = []
        
        for line in text.split('\n'):
            if not line.strip() and current_para:
                paragraphs.append('\n'.join(current_para))
                current_para = []
            elif line.strip():
                current_para.append(line)
        
        # Add the last paragraph if it exists
        if current_para:
            paragraphs.append('\n'.join(current_para))
        
        # Create chunks from paragraphs
        chunks = []
        current_chunk = []
        current_length = 0
        
        for para in paragraphs:
            para_length = len(para)
            
            # If adding this paragraph would exceed the chunk size and we already have content,
            # finish the current chunk and start a new one
            if current_length + para_length > chunk_size and current_chunk:
                chunks.append('\n\n'.join(current_chunk))
                
                # For overlap, keep some paragraphs from the end of the previous chunk
                overlap_size = 0
                overlap_paras = []
                
                # Work backwards through current_chunk to build overlap
                for p in reversed(current_chunk):
                    p_len = len(p)
                    if overlap_size + p_len <= overlap:
                        overlap_paras.insert(0, p)
                        overlap_size += p_len
                    else:
                        break
                
                # Start new chunk with overlap paragraphs
                current_chunk = overlap_paras
                current_length = overlap_size
            
            # Add the paragraph to the current chunk
            current_chunk.append(para)
            current_length += para_length
            
            # If we've exceeded the chunk size by a lot, finish this chunk
            if current_length >= chunk_size * 1.5:
                chunks.append('\n\n'.join(current_chunk))
                current_chunk = []
                current_length = 0
        
        # Add the last chunk if it exists
        if current_chunk:
            chunks.append('\n\n'.join(current_chunk))
        
        return chunks
    
    @staticmethod
    def _score_chunk_relevance(chunk, question_keywords, vessel_keywords, topic_keywords=None):
        """
        Score a chunk's relevance to the question
        
        Args:
            chunk (str): The text chunk
            question_keywords (list): Keywords from the question
            vessel_keywords (list): Keywords related to the vessel type
            topic_keywords (list, optional): Additional topic keywords
            
        Returns:
            float: A relevance score
        """
        if topic_keywords is None:
            topic_keywords = []
            
        chunk_lower = chunk.lower()
        score = 0
        
        # Score based on question keywords
        for keyword in question_keywords:
            if keyword.lower() in chunk_lower:
                score += 1
                # Bonus for multiple occurrences
                score += 0.2 * chunk_lower.count(keyword.lower())
        
        # Higher score for topic-specific keywords
        for keyword in topic_keywords:
            if keyword.lower() in chunk_lower:
                score += 3
                # Bonus for multiple occurrences of topic keywords
                score += 0.5 * chunk_lower.count(keyword.lower())
        
        # Score based on vessel type
        for keyword in vessel_keywords:
            if keyword.lower() in chunk_lower:
                score += 2
        
        # Bonus for chunks with section headers that might indicate relevance
        if any(header in chunk_lower for header in [
            "training", "certification", "safety", "equipment", "requirements", 
            "qualifications", "reporting", "incidents", "accidents"
        ]):
            score += 2
            
        return score
    
    @staticmethod
    def _extract_relevant_sections(text, keywords, vessel_keywords, topic_keywords=None):
        """
        Extract the most relevant sections from text based on keywords
        
        Args:
            text (str): The full text content
            keywords (list): List of question keywords
            vessel_keywords (list): List of vessel-specific keywords
            topic_keywords (list, optional): List of topic-specific keywords
            
        Returns:
            str: The most relevant sections of text
        """
        if topic_keywords is None:
            topic_keywords = []
            
        # Split text into paragraphs, preserving more context
        paragraphs = []
        current_chunk = []
        lines = text.split('\n')
        
        for line in lines:
            if not line.strip() and current_chunk:
                paragraphs.append('\n'.join(current_chunk))
                current_chunk = []
            elif line.strip():
                current_chunk.append(line)
                
                if len(current_chunk) >= 5:
                    paragraphs.append('\n'.join(current_chunk))
                    current_chunk = current_chunk[-2:]  # Keep some overlap for context
        
        if current_chunk:
            paragraphs.append('\n'.join(current_chunk))
        
        scored_paragraphs = []
        for para in paragraphs:
            if len(para.strip()) < 20:  # Skip very short paragraphs
                continue
                
            para_lower = para.lower()
            score = 0
            
            # Score based on question keywords
            for keyword in keywords:
                if keyword.lower() in para_lower:
                    score += 1
                    # Bonus for multiple occurrences
                    score += 0.2 * para_lower.count(keyword.lower())
            
            # Higher score for topic-specific keywords
            for keyword in topic_keywords:
                if keyword.lower() in para_lower:
                    score += 3
                    score += 0.5 * para_lower.count(keyword.lower())
            
            # Score based on vessel type
            for keyword in vessel_keywords:
                if keyword.lower() in para_lower:
                    score += 2
            
            # Bonus for paragraphs with section headers that might indicate relevance
            if any(header in para_lower for header in [
                "training", "certification", "safety", "equipment", "requirements", 
                "qualifications", "reporting", "incidents", "accidents"
            ]):
                score += 2
                
            scored_paragraphs.append((para, score))
        
        scored_paragraphs.sort(key=lambda x: x[1], reverse=True)
        
        # Include ALL relevant paragraphs, prioritizing by score
        # No arbitrary limits on number of paragraphs - include all with any relevance
        
        # Include paragraphs with minimal relevance
        relevant_paragraphs = [p for p, s in scored_paragraphs if s >= 0]
        
        # Get paragraphs from scored_paragraphs in order of score
        selected_paragraphs = [p for p, s in scored_paragraphs if s >= 0]
        
        # If no paragraphs have a score > 0, include some anyway
        if not any(s > 0 for _, s in scored_paragraphs):
            # Take the first 10 paragraphs as a fallback
            selected_paragraphs = [p for p, _ in scored_paragraphs[:10]]
        
        # Increased paragraph limit to include more content
        if len(selected_paragraphs) > 60:  # Allow up to 60 paragraphs per document
            selected_paragraphs = selected_paragraphs[:60]
        
        # Ensure paragraphs are in their original order for better context
        # Extract paragraph positions in the original text
        para_positions = [(i, text.find(para)) for i, para in enumerate(selected_paragraphs) if text.find(para) != -1]
        # Sort by position in the original text
        para_positions.sort(key=lambda x: x[1])
        # Reorder selected paragraphs
        selected_paragraphs = [selected_paragraphs[i] for i, _ in para_positions]
        
        # Combine paragraphs into a single text
        relevant_text = ""
        for para in selected_paragraphs:
            if para.strip():  # Skip empty paragraphs
                relevant_text += para + "\n\n"
        
        return relevant_text
    
    @staticmethod
    def _extract_keywords(text):
        common_words = ["the", "and", "or", "a", "an", "in", "on", "at", "to", "for", "with", "by", "is", "are", "was", "were"]
        words = text.lower().split()
        keywords = [word.strip(".,?!()[]{}\"'") for word in words if len(word) > 3 and word.lower() not in common_words]
        
        keywords = list(set(keywords))
        
        return keywords
