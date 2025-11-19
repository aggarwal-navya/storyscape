from django.contrib import admin
from .models import Story, StoryPart, Choice, Comment, UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'bio']
    search_fields = ['user__username']


@admin.register(Story)
class StoryAdmin(admin.ModelAdmin):
    list_display = ['title', 'author', 'created_at']
    list_filter = ['created_at']
    search_fields = ['title', 'description']


@admin.register(StoryPart)
class StoryPartAdmin(admin.ModelAdmin):
    list_display = ['title', 'story', 'is_root', 'created_at']
    list_filter = ['is_root', 'created_at']
    search_fields = ['title', 'content']


@admin.register(Choice)
class ChoiceAdmin(admin.ModelAdmin):
    list_display = ['text', 'part', 'votes', 'created_at']
    list_filter = ['created_at']


# Removed VoteAdmin since we're changing to a question-based system
# @admin.register(Vote)
# class VoteAdmin(admin.ModelAdmin):
#     list_display = ['user', 'choice', 'part', 'voted_at']
#     list_filter = ['voted_at']


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ['author', 'part', 'created_at']
    list_filter = ['created_at']