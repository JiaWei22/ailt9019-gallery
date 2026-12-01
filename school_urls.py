from django.urls import path,include
from school_audit import assignments
from results import review_results
urlpatterns=[path('gallery-2026/manage/review-results/',review_results,name='live_review_results'),path('gallery-2026/manage/assignments/',assignments,name='final_assignment_audit'),path('gallery-2026/',include('showcase.urls'))]
