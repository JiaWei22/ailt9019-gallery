"""Same-path routing to the isolated local QA worker. No production session access."""
from http.client import HTTPConnection, HTTPException
from http.cookies import SimpleCookie
from django.http import HttpResponse, HttpResponseRedirect, StreamingHttpResponse
from django.utils.cache import add_never_cache_headers,patch_vary_headers
PREFIX='/gallery-2026/'
MODE='ailt26_student_test'
class StudentTestDispatch:
    def __init__(self,get_response):self.get_response=get_response
    def __call__(self,request):
        if request.method=='GET' and request.path==PREFIX and request.GET.get('student_test') in ('0','1'):
            enter=request.GET['student_test']=='1'
            response=HttpResponseRedirect(PREFIX+('login/' if enter else ''))
            response.set_cookie(MODE,'1' if enter else '',max_age=8*3600 if enter else 0,path=PREFIX,secure=True,httponly=True,samesite='Lax')
            add_never_cache_headers(response)
            return response
        if request.COOKIES.get(MODE)!='1' or not request.path.startswith(PREFIX) or request.path.startswith((PREFIX+'manage/',PREFIX+'acceptance/')):
            return self.get_response(request)
        conn=HTTPConnection('127.0.0.1',8117,timeout=45)
        h={'Host':'ailt9019.cds.hku.hk','X-Forwarded-Proto':'https','Cookie':'; '.join(k+'='+v for k,v in request.COOKIES.items() if k in ('qa26_session','qa26_csrf'))}
        for k in ('Content-Type','Origin','Referer','Accept','User-Agent','X-CSRFToken','Range'):
            if k in request.headers:h[k]=request.headers[k]
        try:
            conn.request(request.method,request.get_full_path(),body=request.body or None,headers=h)
            source=conn.getresponse()
        except (OSError,HTTPException):
            conn.close()
            return HttpResponse('Student test temporarily unavailable.',status=503)
        def stream():
            try:
                while chunk:=source.read(65536):yield chunk
            finally:source.close();conn.close()
        result=StreamingHttpResponse(stream(),status=source.status)
        for k,v in source.getheaders():
            if k.lower()=='set-cookie':
                cookie=SimpleCookie();cookie.load(v)
                for name,m in cookie.items():
                    if name in ('qa26_session','qa26_csrf'):result.cookies[name]=m
            elif k.lower() in ('content-type','content-length','content-disposition','location','x-frame-options','x-content-type-options','referrer-policy','cross-origin-opener-policy'):result[k]=v
        add_never_cache_headers(result);patch_vary_headers(result,['Cookie'])
        return result
