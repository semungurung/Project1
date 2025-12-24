import os
import json
import hashlib
from datetime import datetime
from django.core.cache import cache
from django.conf import settings

class DocumentCache:
    CACHE_VERSION_KEY = "document_cache_version"
    DOCUMENT_HASH_KEY = "document_content_hash"
    CACHE_TIMEOUT = 60 * 60 * 24 * 365  # 1 year cache (since documents are updated rarely)
    
    @staticmethod
    def get_cache_version():
        version = cache.get(DocumentCache.CACHE_VERSION_KEY)
        if not version:
            version = str(int(datetime.now().timestamp()))
            cache.set(DocumentCache.CACHE_VERSION_KEY, version, None)  # No expiration
        return version
    
    @staticmethod
    def invalidate_cache():
        new_version = str(int(datetime.now().timestamp()))
        cache.set(DocumentCache.CACHE_VERSION_KEY, new_version, None)  # No expiration
        print(f"Cache invalidated. New version: {new_version}")
        return new_version
    
    @staticmethod
    def get_document_hash():
        doc_hash = cache.get(DocumentCache.DOCUMENT_HASH_KEY)
        if not doc_hash:
            doc_hash = DocumentCache.calculate_document_hash()
            cache.set(DocumentCache.DOCUMENT_HASH_KEY, doc_hash, None)  # No expiration
        return doc_hash
    
    @staticmethod
    def calculate_document_hash():
        from core.models import ProcessedContent
        
        contents = ProcessedContent.objects.all().order_by('id')
        
        content_data = []
        for content in contents:
            content_data.append({
                'id': content.id,
                'document_id': content.document.id,
                'document_title': content.document.title,
                'processed_date': content.processed_date.isoformat(),
                'content_length': len(content.content)
            })
        
        content_json = json.dumps(content_data, sort_keys=True)
        return hashlib.md5(content_json.encode()).hexdigest()
    
    @staticmethod
    def check_documents_changed():
        """
        Check if documents have changed since last cache
        
        Returns:
            bool: True if documents have changed, False otherwise
        """
        current_hash = DocumentCache.calculate_document_hash()
        stored_hash = DocumentCache.get_document_hash()
        
        if current_hash != stored_hash:
            # Update stored hash
            cache.set(DocumentCache.DOCUMENT_HASH_KEY, current_hash, None)  # No expiration
            return True
        
        return False
    
    @staticmethod
    def generate_cache_key(question_text, vessel_category):
        """
        Generate a cache key for a question
        
        Args:
            question_text (str): The question text
            vessel_category (str): The vessel category
            
        Returns:
            str: The cache key
        """
        # Include cache version in the key to invalidate all caches when needed
        version = DocumentCache.get_cache_version()
        combined = f"{version}|{question_text}|{vessel_category}"
        return f"question_response_{hashlib.md5(combined.encode()).hexdigest()}"
    
    @staticmethod
    def get_cached_response(question_text, vessel_category):
        """
        Get cached response for a question
        
        Args:
            question_text (str): The question text
            vessel_category (str): The vessel category
            
        Returns:
            dict: The cached response or None if not found
        """
        # Check if documents have changed
        if DocumentCache.check_documents_changed():
            # Invalidate cache if documents have changed
            DocumentCache.invalidate_cache()
            return None
        
        # Generate cache key
        cache_key = DocumentCache.generate_cache_key(question_text, vessel_category)
        
        # Get from cache
        return cache.get(cache_key)
    
    @staticmethod
    def cache_response(question_text, vessel_category, response):
        """
        Cache response for a question
        
        Args:
            question_text (str): The question text
            vessel_category (str): The vessel category
            response (dict): The response to cache
            
        Returns:
            bool: True if cached successfully, False otherwise
        """
        try:
            # Generate cache key
            cache_key = DocumentCache.generate_cache_key(question_text, vessel_category)
            
            # Store in cache with long timeout
            cache.set(cache_key, response, DocumentCache.CACHE_TIMEOUT)
            return True
        except Exception as e:
            print(f"Error caching response: {str(e)}")
            return False
