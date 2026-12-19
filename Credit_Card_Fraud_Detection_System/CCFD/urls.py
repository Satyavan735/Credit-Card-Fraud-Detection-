from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name="index"),
    path('home/', views.home, name="home"),
    path('login/',views.login,name="login"),
    path('register/',views.register,name="register"),
    path('dashboard/',views.dashboard,name="dashboard"),
    path('logout/',views.logout,name="logout"),
    path('administration/',views.administration,name="administration"),
    path('reports/',views.reports,name="reports"),
    path('upload_file/', views.upload_file, name='upload_file'),
    path('cancel_upload/',views.cancel_upload,name="cancel_upload"),
    path('upload_dataset/', views.upload_dataset, name='upload_dataset'),
    path('view_data/', views.view_data, name='view_data'),
    path('delete_File/', views.delete_File, name='delete_File'),
    path('analysis/', views.analysis, name='analysis'),
    path('prediction/', views.prediction, name='prediction'),
    
  
]
