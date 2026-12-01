from pathlib import Path
from django.conf import settings
from django.http import HttpResponse
from django.utils.cache import add_never_cache_headers
class OpeningGate:
    def __init__(self,get_response): self.get_response=get_response
    def __call__(self,request):
        path=request.path_info
        if path.startswith(('/gallery-2026/manage/','/gallery-2026/course/')) or (settings.ROOT/'students-open').is_file():
            return self.get_response(request)
        from showcase.authentication import staff_identity
        if staff_identity(request):
            return self.get_response(request)
        response=HttpResponse('<html lang="en"><title>AILT9019 Project Gallery</title><main><p>Final voting deadline: 29 November 2026, 23:59 (Hong Kong time).</p></main></html>')
        add_never_cache_headers(response)
        return response
