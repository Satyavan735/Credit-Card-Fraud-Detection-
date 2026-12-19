
from django.contrib import admin
from django.urls import path, include
from . import views

urlpatterns = [
    path('',views.admin_sign_in,name="signin"),
    path('admindashboard/',views.dashboard,name="admindashboard"),
    path('profile/',views.profile,name="profile"),
    path('users/',views.users,name="users"),
    path('signup/',views.signup,name="signup"),
    path('logout1/',views.logout1,name="logout1")

]
