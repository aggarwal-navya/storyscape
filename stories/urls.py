from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('story/<int:story_id>/', views.story_detail, name='story_detail'),
    path('story/<int:story_id>/part/<int:part_id>/', views.story_detail, name='story_detail_part'),
    path('create/', views.create_story, name='create_story'),
    path('story/<int:story_id>/choice/<int:choice_id>/add-part/', views.create_part, name='create_part'),
    path('story/<int:story_id>/add-part/', views.create_part_after_first, name='create_part_after_first'),
    path('part/<int:part_id>/next/', views.show_next_part, name='show_next_part'),
    # Removed voting URL since we're changing to a question-based system
    path('comment/<int:part_id>/', views.add_comment, name='add_comment'),
    path('comment/<int:comment_id>/delete/', views.delete_comment, name='delete_comment'),
    path('user/<str:username>/', views.user_profile, name='user_profile'),
    path('user/<str:username>/notifications/', views.user_notifications, name='user_notifications'),
    path('story/<int:story_id>/delete/', views.delete_story, name='delete_story'),
    path('profile/remove-picture/', views.remove_profile_picture, name='remove_profile_picture'),
    path('story/<int:story_id>/like/', views.like_story, name='like_story'),  # Add this line for likes functionality
    # Add editing URLs
    path('story/<int:story_id>/edit/', views.edit_story, name='edit_story'),
    path('part/<int:part_id>/edit/', views.edit_part, name='edit_part'),
    # Removed edit_choice URL since we're changing to a question-based system
    # Add edit stories URL
    path('edit-stories/', views.edit_stories, name='edit_stories'),
]