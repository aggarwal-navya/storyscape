from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, authenticate
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib import messages
from django.http import JsonResponse, HttpRequest, HttpResponse
from django.db import models
from django.db.models import Count, Q
from django.utils import timezone
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.conf import settings
from django import forms
from typing import Optional
from .models import Story, StoryPart, Choice, Comment, UserProfile

class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email", "password1", "password2")

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
        return user


def home(request: HttpRequest) -> HttpResponse:
    # Get all stories ordered by creation date
    all_stories = Story.objects.all().select_related('author').order_by('-created_at')  # type: ignore
    
    # Organize stories by genre
    fiction_stories = all_stories.filter(genre='fiction')[:6]
    sci_fi_stories = all_stories.filter(genre='sci-fi')[:6]
    real_stories = all_stories.filter(genre='real')[:6]
    non_fiction_stories = all_stories.filter(genre='non-fiction')[:6]
    
    # Get top stories by views only (removed votes since we're changing to a question-based system)
    top_stories = all_stories.annotate(
        total_engagement=models.F('views')
    ).order_by('-total_engagement')[:6]
    
    context = {
        'fiction_stories': fiction_stories,
        'sci_fi_stories': sci_fi_stories,
        'real_stories': real_stories,
        'non_fiction_stories': non_fiction_stories,
        'top_stories': top_stories,
    }
    return render(request, 'stories/index.html', context)


def register(request: HttpRequest) -> HttpResponse:
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Welcome to StoryScape! Start creating your own stories.')
            return redirect('home')
    else:
        form = CustomUserCreationForm()
    return render(request, 'stories/register.html', {'form': form})


def login_view(request: HttpRequest) -> HttpResponse:
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f'Welcome back, {username}!')
                return redirect('home')
    else:
        form = AuthenticationForm()
    return render(request, 'stories/login.html', {'form': form})


def story_detail(request: HttpRequest, story_id: int, part_id: Optional[int] = None) -> HttpResponse:
    story = get_object_or_404(Story, id=story_id)
    
    # Increment view count
    story.views += 1
    story.save()
    
    if part_id:
        part = get_object_or_404(StoryPart, id=part_id, story=story)
    else:
        part = story.get_root_part()
        if not part:
            messages.warning(request, 'This story has no parts yet.')
            return redirect('home')
    
    choices = part.choices.all()
    comments = part.comments.select_related('author').all()
    
    context = {
        'story': story,
        'part': part,
        'choices': choices,
        'comments': comments,
    }
    return render(request, 'stories/story_detail.html', context)


@login_required
def create_story(request):
    if request.method == 'POST':
        title = request.POST.get('title')
        description = request.POST.get('description')
        genre = request.POST.get('genre', 'fiction')
        part_title = request.POST.get('part_title')
        content = request.POST.get('content')
        
        # Create story
        story = Story.objects.create(  # type: ignore
            title=title,
            description=description,
            genre=genre,
            author=request.user
        )
        
        # Create first part
        part = StoryPart.objects.create(  # type: ignore
            story=story,
            title=part_title,
            content=content,
            is_root=True
        )
        
        # Create choices
        for i in range(1, 4):
            choice_text = request.POST.get(f'choice_{i}')
            if choice_text:
                Choice.objects.create(  # type: ignore
                    part=part,
                    text=choice_text
                )
        
        messages.success(request, 'Story created successfully!')
        return redirect('story_detail', story_id=story.id)
    
    return render(request, 'stories/create_story.html')


@login_required
def create_part(request, story_id, choice_id):
    story = get_object_or_404(Story, id=story_id)
    choice = get_object_or_404(Choice, id=choice_id)
    
    # Only the story author can add parts
    if story.author != request.user:
        messages.error(request, 'Only the story author can add new parts.')
        return redirect('story_detail', story_id=story.id)
    
    if request.method == 'POST':
        title = request.POST.get('title')
        content = request.POST.get('content')
        
        # Create new part
        part = StoryPart.objects.create(  # type: ignore
            story=story,
            title=title,
            content=content,
            parent_choice=choice
        )
        
        # Link the choice to this new part
        choice.next_part = part
        choice.save()
        
        # Create new choices for this part
        for i in range(1, 4):
            choice_text = request.POST.get(f'choice_{i}')
            if choice_text:
                Choice.objects.create(  # type: ignore
                    part=part,
                    text=choice_text
                )
        
        messages.success(request, 'Story part added successfully!')
        return redirect('story_detail_part', story_id=story.id, part_id=part.id)
    
    context = {
        'story': story,
        'choice': choice,
    }
    return render(request, 'stories/create_part.html', context)


@login_required
def create_part_after_first(request, story_id):
    story = get_object_or_404(Story, id=story_id)
    
    # Only the story author can add parts
    if story.author != request.user:
        messages.error(request, 'Only the story author can add new parts.')
        return redirect('story_detail', story_id=story.id)
    
    # Get the root part
    root_part = story.get_root_part()
    if not root_part:
        messages.error(request, 'Story does not have a root part.')
        return redirect('story_detail', story_id=story.id)
    
    if request.method == 'POST':
        title = request.POST.get('title')
        content = request.POST.get('content')
        
        # Create new part
        part = StoryPart.objects.create(  # type: ignore
            story=story,
            title=title,
            content=content
        )
        
        # Create new choices for this part
        for i in range(1, 4):
            choice_text = request.POST.get(f'choice_{i}')
            if choice_text:
                Choice.objects.create(  # type: ignore
                    part=part,
                    text=choice_text
                )
        
        messages.success(request, 'Story part added successfully!')
        return redirect('story_detail_part', story_id=story.id, part_id=part.id)
    
    context = {
        'story': story,
        'root_part': root_part,
    }
    return render(request, 'stories/create_part_after_first.html', context)


def show_next_part(request, part_id):
    """Show the next part of a story if it exists, otherwise redirect to create a new part"""
    part = get_object_or_404(StoryPart, id=part_id)
    
    # Check if there's a next part (first choice that has a next_part)
    first_choice_with_next = part.choices.filter(next_part__isnull=False).first()
    
    if first_choice_with_next and first_choice_with_next.next_part:
        # Redirect to the next part
        return redirect('story_detail_part', story_id=part.story.id, part_id=first_choice_with_next.next_part.id)
    else:
        # No next part exists, redirect to create a new part
        # For root part, use create_part_after_first
        if part.is_root:
            return redirect('create_part_after_first', story_id=part.story.id)
        else:
            # For non-root parts, we need to find a choice to attach to
            # We'll use the first choice for simplicity
            first_choice = part.choices.first()
            if first_choice:
                return redirect('create_part', story_id=part.story.id, choice_id=first_choice.id)
            else:
                # If no choices exist, redirect to story detail
                messages.warning(request, 'This part has no choices to attach a new part to.')
                return redirect('story_detail_part', story_id=part.story.id, part_id=part.id)


@login_required
def add_comment(request: HttpRequest, part_id: int) -> HttpResponse:
    if request.method == 'POST':
        part = get_object_or_404(StoryPart, id=part_id)
        content = request.POST.get('content')
        
        if content:
            Comment.objects.create(  # type: ignore
                part=part,
                author=request.user,  # type: ignore
                content=content
            )
            messages.success(request, 'Comment added!')
        
        return redirect('story_detail_part', story_id=part.story.id, part_id=part.id)
    
    return redirect('home')


def user_profile(request: HttpRequest, username: str) -> HttpResponse:
    profile_user = get_object_or_404(User, username=username)
    user_stories = Story.objects.filter(author=profile_user).order_by('-created_at')  # type: ignore
    
    # Ensure profile exists
    profile, created = UserProfile.objects.get_or_create(user=profile_user)  # type: ignore
    
    # Handle profile updates (picture upload and bio update)
    if request.method == 'POST':
        # Check if user is authenticated and is the profile owner
        if request.user.is_authenticated and request.user == profile_user:  # type: ignore
            if 'profile_picture' in request.FILES:
                # Handle profile picture upload
                profile.profile_picture = request.FILES['profile_picture']
                profile.save()
                messages.success(request, 'Profile picture updated successfully!')
                return redirect('user_profile', username=username)
            elif 'bio' in request.POST:
                # Handle bio update
                bio = request.POST.get('bio', '')
                profile.bio = bio
                profile.save()
                messages.success(request, 'Bio updated successfully!')
                return redirect('user_profile', username=username)
        else:
            messages.error(request, 'You are not authorized to make changes to this profile.')
            return redirect('user_profile', username=username)
    
    context = {
        'profile_user': profile_user,
        'user_stories': user_stories,
        'profile': profile,
    }
    return render(request, 'stories/user_profile.html', context)


@login_required
def delete_story(request: HttpRequest, story_id: int) -> HttpResponse:
    story = get_object_or_404(Story, id=story_id)
    
    # Only the author can delete their story
    if story.author != request.user:  # type: ignore
        messages.error(request, 'You can only delete your own stories.')
        return redirect('home')
    
    if request.method == 'POST':
        story_title = story.title
        story.delete()
        messages.success(request, f'Story "{story_title}" has been deleted.')
        return redirect('user_profile', username=request.user.username)  # type: ignore
    
    return redirect('story_detail', story_id=story.id)


@login_required
def remove_profile_picture(request: HttpRequest) -> HttpResponse:
    if request.method == 'POST':
        profile, created = UserProfile.objects.get_or_create(user=request.user)  # type: ignore
        if profile.profile_picture:
            profile.profile_picture.delete()
            profile.save()
            messages.success(request, 'Profile picture removed successfully!')
        return redirect('user_profile', username=request.user.username)  # type: ignore
    return redirect('home')


@login_required
def delete_comment(request: HttpRequest, comment_id: int) -> HttpResponse:
    comment = get_object_or_404(Comment, id=comment_id)
    
    # Only the comment author can delete it
    if comment.author != request.user:  # type: ignore
        messages.error(request, 'You can only delete your own comments.')
        return redirect('story_detail_part', story_id=comment.part.story.id, part_id=comment.part.id)
    
    if request.method == 'POST':
        part = comment.part
        comment.delete()
        messages.success(request, 'Comment deleted successfully!')
        return redirect('story_detail_part', story_id=part.story.id, part_id=part.id)
    
    return redirect('home')


@login_required
def like_story(request: HttpRequest, story_id: int) -> HttpResponse:
    story = get_object_or_404(Story, id=story_id)
    
    if request.method == 'POST':
        if request.user in story.likes.all():  # type: ignore
            story.likes.remove(request.user)  # type: ignore
            messages.success(request, 'You unliked this story.')
        else:
            story.likes.add(request.user)  # type: ignore
            messages.success(request, 'You liked this story!')
        
        # Redirect back to the story detail page
        return redirect('story_detail', story_id=story.id)
    else:
        # If not a POST request, redirect back to the story detail page
        return redirect('story_detail', story_id=story.id)


@login_required
def edit_story(request: HttpRequest, story_id: int) -> HttpResponse:
    story = get_object_or_404(Story, id=story_id)
    
    # Only the author can edit their story
    if story.author != request.user:  # type: ignore
        messages.error(request, 'You can only edit your own stories.')
        return redirect('home')
    
    if request.method == 'POST':
        title = request.POST.get('title')
        description = request.POST.get('description')
        genre = request.POST.get('genre', 'fiction')
        
        if title and description:
            story.title = title
            story.description = description
            story.genre = genre
            story.save()
            messages.success(request, 'Story updated successfully!')
            return redirect('user_profile', username=request.user.username)  # type: ignore
        else:
            messages.error(request, 'Please fill in all required fields.')
    
    context = {
        'story': story,
    }
    return render(request, 'stories/edit_story.html', context)


@login_required
def edit_part(request: HttpRequest, part_id: int) -> HttpResponse:
    part = get_object_or_404(StoryPart, id=part_id)
    
    # Only the story author can edit parts
    if part.story.author != request.user:  # type: ignore
        messages.error(request, 'You can only edit parts of your own stories.')
        return redirect('home')
    
    if request.method == 'POST':
        title = request.POST.get('title')
        content = request.POST.get('content')
        
        if title and content:
            part.title = title
            part.content = content
            part.save()
            messages.success(request, 'Part updated successfully!')
            return redirect('story_detail_part', story_id=part.story.id, part_id=part.id)
        else:
            messages.error(request, 'Please fill in all required fields.')
    
    context = {
        'part': part,
        'story': part.story,
    }
    return render(request, 'stories/edit_part.html', context)


def user_notifications(request: HttpRequest, username: str) -> HttpResponse:
    # Only allow users to view their own notifications
    if request.user.username != username:  # type: ignore
        messages.error(request, 'You can only view your own notifications.')
        return redirect('home')
    
    # Get the user
    user = get_object_or_404(User, username=username)
    
    # Mark notifications as seen
    profile, created = UserProfile.objects.get_or_create(user=user)  # type: ignore
    profile.last_notification_view = timezone.now()
    profile.save()
    
    # Get all comments on user's stories
    comments = Comment.objects.filter(part__story__author=user).select_related('author', 'part__story').order_by('-created_at')  # type: ignore
    
    # Remove votes since we're changing to a question-based system
    # votes = Vote.objects.filter(part__story__author=user).select_related('user', 'choice', 'part__story').order_by('-voted_at')  # type: ignore
    
    context = {
        'comments': comments,
        # 'votes': votes,  # Removed since we're changing to a question-based system
    }
    return render(request, 'stories/notifications.html', context)


@login_required
def edit_stories(request: HttpRequest) -> HttpResponse:
    # Get all stories for the current user
    user_stories = Story.objects.filter(author=request.user).order_by('-created_at')  # type: ignore
    
    context = {
        'user_stories': user_stories,
    }
    return render(request, 'stories/edit_stories.html', context)
