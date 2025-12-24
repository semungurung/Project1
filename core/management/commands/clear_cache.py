from django.core.management.base import BaseCommand
from django.core.cache import cache
from core.document_cache import DocumentCache

class Command(BaseCommand):
    help = 'Clear the Django cache and/or document cache'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--all',
            action='store_true',
            help='Clear all caches (both Django cache and document cache)',
        )
        parser.add_argument(
            '--document-cache',
            action='store_true',
            help='Clear only the document cache (invalidate document responses)',
        )

    def handle(self, *args, **options):
        if options['all']:
            # Clear all caches
            cache.clear()
            self.stdout.write(self.style.SUCCESS('Successfully cleared all caches'))
        elif options['document_cache']:
            # Invalidate only the document cache
            new_version = DocumentCache.invalidate_cache()
            self.stdout.write(self.style.SUCCESS(f'Successfully invalidated document cache (new version: {new_version})'))
        else:
            # Default: clear all caches
            cache.clear()
            self.stdout.write(self.style.SUCCESS('Successfully cleared all caches'))
            
        self.stdout.write(self.style.SUCCESS('Cache clearing complete'))
