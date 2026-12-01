from django.urls import include, path
from results import review_results
from school_audit import assignments
# Isolated rehearsal only; preserve original W5 URLConf unchanged.
urlpatterns = [path('w13/manage/review-results/', review_results, name='live_review_results'), path('w13/manage/assignments/', assignments, name='final_assignment_audit'), path('w13/', include('showcase.urls')), path('', include('config.urls'))]
