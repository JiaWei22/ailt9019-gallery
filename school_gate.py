from pathlib import Path
from django.conf import settings
from django.http import HttpResponse
from django.utils.cache import add_never_cache_headers
class OpeningGate:
    def __init__(self,get_response): self.get_response=get_response
    def __call__(self,request):
        path=request.path_info
        student_access = getattr(settings, 'GALLERY_STUDENT_ACCESS', None)
        if student_access is None:
            # Preserve existing deployments that use the historical marker file.
            student_access = (settings.ROOT/'students-open').is_file()
        if path.startswith(('/gallery-2026/manage/','/gallery-2026/course/')) or student_access:
            return self.get_response(request)
        from showcase.authentication import staff_identity
        if staff_identity(request):
            return self.get_response(request)
        response=HttpResponse('<html lang="en"><title>Project Gallery</title><main><p>The Gallery is not open to students yet. Please check the course announcement for access details.</p></main></html>')
        add_never_cache_headers(response)
        return response
