from django.http import HttpResponseForbidden,HttpResponseRedirect
from django.urls import path,include
from django.views.decorators.cache import never_cache
from school_gate import OpeningGate
from showcase.models import Project,Event
from showcase.views import identity,login
from showcase.authentication import staff_identity

EVENT=2
PREFIX='/gallery-2026/acceptance/'
def allowed_codes():
    from showcase.models import EventConfig
    codes=EventConfig.objects.filter(event_id=EVENT).values_list('participant_codes',flat=True).first() or []
    return {code for code in codes if code.startswith('R-ACCEPT-')}
def deny():
    return HttpResponseForbidden('This activity is restricted.')
@never_cache
def acceptance_login(request):
    if request.method=='POST' and 'R-'+request.POST.get('account','').strip().upper().removeprefix('R-') not in allowed_codes():
        return deny()
    return login(request)
urlpatterns=[path('gallery-2026/acceptance/login/',acceptance_login),path('gallery-2026/acceptance/',include('showcase.urls'))]

class AcceptanceGate(OpeningGate):
    def __call__(self,r):
        inside=r.path_info.startswith(PREFIX)
        staff=staff_identity(r)
        if not inside:
            if r.path_info.startswith('/gallery-2026/manage/'):
                return super().__call__(r)
            if not staff and r.session.get('w13_identity'):
                user=identity(r)
                if user and user.code in allowed_codes():
                    return HttpResponseRedirect(PREFIX) if r.method=='GET' else deny()
            if not staff and (str(EVENT) in r.GET.getlist('event')+r.POST.getlist('event')):
                return deny()
            return super().__call__(r)
        if r.path_info.startswith(PREFIX+'manage/'):
            return HttpResponseRedirect('/gallery-2026/manage/?event=2')
        r.urlconf='acceptance'
        if not Event.objects.filter(pk=EVENT,opened=True).exists() and not staff:return deny()
        if r.path_info==PREFIX+'login/':return self.get_response(r)
        user=identity(r)
        if not staff and not user:return HttpResponseRedirect(PREFIX+'login/')
        if not staff and user.code not in allowed_codes():return deny()
        if any(x!=str(EVENT) for x in r.GET.getlist('event')+r.POST.getlist('event')):return deny()
        q=r.GET.copy();q['event']=str(EVENT);r.GET=q
        return self.get_response(r)
    def process_view(self,r,view,args,kwargs):
        if staff_identity(r):return None
        match=r.resolver_match
        if not match or match.app_name!='showcase':return None
        inside=r.path_info.startswith(PREFIX)
        if match.url_name in ('project','exhibit_detail'):
            event_id=Project.objects.filter(pk=kwargs['pk']).values_list('event_id',flat=True).first()
            if inside!=(event_id==EVENT):return deny()
        if match.url_name=='course_report' and inside!=(kwargs['event_id']==EVENT):return deny()
        return None
