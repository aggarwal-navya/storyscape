from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.db.models.signals import post_save
from django.dispatch import receiver
from typing import Optional
import random
import string


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    profile_picture = models.ImageField(upload_to='profile_pics/', null=True, blank=True)
    bio = models.TextField(max_length=500, blank=True)
    last_notification_view = models.DateTimeField(null=True, blank=True)
    
    def __str__(self) -> str:
        return f"{self.user.username}'s profile"  # type: ignore
    
    def get_profile_picture_url(self) -> str:
        if self.profile_picture:
            return self.profile_picture.url  # type: ignore
        return ''  # Default will be handled in template
    
    def get_total_comments(self) -> int:
        # Count comments on stories authored by this user
        return Comment.objects.filter(part__story__author=self.user).count()  # type: ignore
    
    def get_new_comments(self) -> int:
        # Count new comments on stories authored by this user
        if not self.last_notification_view:
            return self.get_total_comments()
        return Comment.objects.filter(part__story__author=self.user, created_at__gt=self.last_notification_view).count()  # type: ignore
    
    @property
    def total_comments(self) -> int:
        return self.get_total_comments()
    
    @property
    def new_notifications(self) -> int:
        return self.get_new_comments()


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(user=instance)  # type: ignore


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    if hasattr(instance, 'profile'):
        instance.profile.save()


class Story(models.Model):
    GENRE_CHOICES = [
        ('fiction', 'Fiction'),
        ('sci-fi', 'Sci-Fi'),
        ('real', 'Real'),
        ('non-fiction', 'Non-Fiction'),
    ]
    
    title = models.CharField(max_length=200)
    description = models.TextField()
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='stories')
    created_at = models.DateTimeField(default=timezone.now)
    views = models.IntegerField(default=0)  # type: ignore
    genre = models.CharField(max_length=20, choices=GENRE_CHOICES, default='fiction')
    likes = models.ManyToManyField(User, related_name='liked_stories', blank=True)  # Add this line for likes functionality
    
    class Meta:
        verbose_name_plural = 'Stories'
        ordering = ['-created_at']
    
    def __str__(self) -> str:
        return self.title  # type: ignore
    
    def get_root_part(self) -> Optional['StoryPart']:
        return self.parts.filter(is_root=True).first()  # type: ignore
    
    def total_likes(self) -> int:
        return self.likes.count()  # type: ignore
    
    def has_unconnected_choices(self) -> bool:
        """Check if the story has any choices without next parts"""
        for part in self.parts.all():  # type: ignore
            for choice in part.choices.all():  # type: ignore
                if not choice.next_part:
                    return True
        return False


class StoryPart(models.Model):
    story = models.ForeignKey(Story, on_delete=models.CASCADE, related_name='parts')
    title = models.CharField(max_length=200)
    content = models.TextField()
    is_root = models.BooleanField(default=False)  # type: ignore
    created_at = models.DateTimeField(default=timezone.now)
    parent_choice = models.OneToOneField('Choice', on_delete=models.SET_NULL, null=True, blank=True, related_name='next_story_part')
    
    class Meta:
        ordering = ['created_at']
    
    def __str__(self) -> str:
        return f"{self.story.title} - {self.title}"  # type: ignore
    
    def get_winning_choice(self) -> Optional['Choice']:
        return self.choices.order_by('-votes').first()  # type: ignore


class Choice(models.Model):
    part = models.ForeignKey(StoryPart, on_delete=models.CASCADE, related_name='choices')
    text = models.CharField(max_length=300)
    next_part = models.ForeignKey(StoryPart, on_delete=models.SET_NULL, null=True, blank=True, related_name='previous_choices')
    votes = models.IntegerField(default=0)  # type: ignore
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        ordering = ['-votes', 'created_at']
    
    def __str__(self) -> str:
        return f"{self.text[:50]} ({self.votes} votes)"  # type: ignore

class Comment(models.Model):
    part = models.ForeignKey(StoryPart, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='comments')
    content = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        ordering = ['created_at']
    
    def __str__(self) -> str:
        return f"{self.author.username} on {self.part}"  # type: ignore

