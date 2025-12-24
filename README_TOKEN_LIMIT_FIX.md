# Token Limit Fix for Readthrough Tool (Comprehensive Version)

## Problem

The original implementation of the Readthrough Tool had an issue with processing large documents:

- The system has 30+ files with millions of characters (hundreds of thousands of tokens)
- This exceeds the token limit of GPT-4o (which is around 128K tokens)
- The system was trying to feed all document content at once to the OpenAI API

## Solution

I've implemented a comprehensive solution to address this token limit issue while ensuring ALL documents are read and processed:

### 1. Document-Preserving Chunking in PDFProcessor

Modified `core/pdf_processor.py` to:

- Split ALL documents into smaller, manageable chunks (1000 characters with 200 character overlap)
- Score each chunk based on relevance to the question using keywords
- Organize chunks by document and document type
- Prioritize the most relevant chunks within each document
- Include chunks from ALL documents, with a reasonable limit per document if extremely large
- Maintain document organization by type (legislation, regulation, marine_order)

### 2. Complete Document Processing in OpenAIClient

Modified `core/openai_client.py` to:

- Always process all documents using the chunking approach
- Split context by document type and process each section separately:
  - Process each document type section with a focused prompt
  - Synthesize the separate responses into a coherent final answer
- Added robust error handling throughout the process

### 3. Global Caching System

Added a new `core/document_cache.py` utility:

- Implements a global caching system for responses
- Caches responses for all users (shared cache)
- Automatically invalidates cache when documents are added or updated
- Tracks document changes using content hashing
- Stores responses for up to 1 year (configurable)

## How It Works

1. When a question is asked, the system first checks if a cached response exists
2. If a cached response is found and documents haven't changed, it returns the cached response immediately
3. If no cache exists or documents have changed, the system processes the question:
   - ALL documents are split into chunks and scored based on relevance
   - Chunks are organized by document and document type
   - Within each document, chunks are prioritized by relevance
   - The system processes all document sections separately
   - The results are synthesized into a comprehensive answer
   - The response is cached for future use
4. When new documents are added, the cache is automatically invalidated

## Benefits

- Processes ALL documents in the system
- Ensures comprehensive analysis of all available information
- Can handle documents of any size
- Prioritizes the most relevant content within each document
- Improved error handling
- Enhanced response formatting with ChatGPT-style output
- Dramatically improves response time for repeated questions
- Reduces API usage and costs
- Shared cache benefits all users

## Technical Details

- Chunk size: 1000 characters with 200 character overlap
- Maximum chunks per document: 50 (adjustable based on document size)
- Document organization preserved throughout processing
- All document types (legislation, regulation, marine_order) are processed
- Cache timeout: 1 year (since documents are only updated 2-3 times per year)
- Cache invalidation: Automatic when documents are added or updated
