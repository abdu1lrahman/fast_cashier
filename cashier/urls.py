from django.urls import path

from . import views

urlpatterns = [
    path("", views.bill_page, name="bill_page"),
    path("api/scan/", views.scan, name="scan"),
    path("api/bill/", views.current_bill, name="current_bill"),
    path("api/bill/<int:bill_id>/close/", views.close_bill, name="close_bill"),
]